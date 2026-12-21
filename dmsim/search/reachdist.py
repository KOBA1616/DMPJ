"""公平な M 到達の分布方式（試作）。引く・めくる・盾から来る札をその場ごとに確率で分け、手を期待値で比べる。

- 層ごとのビーム（reachsearch.reach_target と同じ候補・点数・重複除外）で木を広げ、見えない札が新しく見えた所は search.chance.step で
  確率つきの枝に分ける。木の値は、自分の選択では最大、偶然の枝では確率の重みつき平均。届いた局面は 1＋早さ、届かなければ点数を 0〜MISS_W に写した見積もり。
- 札が見える前の手は、どの枝でも共通の1つの手として比べる。仮の山札の並びを知っている前提の手（並びごとに違う手）は選べない。
- 札の名前・デッキ・コンボには依らない。判定は真の局面で goal.met。"""
from __future__ import annotations

import random

from ..engine import Engine
from ..engine.loop import abstract
from ..engine.view import defn_of, inject_state, mana_pairs, result_of, state_of, turn_of, zone_of
from . import chance
from .bestfirst import TopK, _Settler, light, priority, seen_key
from .infoset import determinize, hidden_cids
from .leaf_eval import Weights
from .reachsearch import GOAL_W, QUIET_KINDS
from .turn import candidates, charge_only_policy

MISS_W = 0.3        # 届かない局面の見積もりの上限
SPEED_W = 0.05      # 1ターン早く届くごとの上乗せ


class _N:
    __slots__ = ("up", "edges", "h", "v", "alias", "keys", "sure")

    def __init__(self, up, h, keys):
        self.up, self.h, self.v, self.keys = up, h, h, keys   # up: 親の番号 / keys: ここまでの自分の手の鍵（手順の持ち越し用）
        self.edges: list = []                                  # [(手, [(確率, 子の番号)])]
        self.alias = None                                      # 同じ局面の先に見つかった節
        self.sure = False                                      # どの枝でも届く


def _key(cur, d, me: int, known) -> bytes:
    """重複除外の鍵。山札の並びは見えないので入れず、位置が分かっている札だけを入れる。"""
    h, ctr = abstract(cur, "in_turn")
    s = state_of(cur)
    hid = set(hidden_cids(s, me, known)[me])
    pinned = tuple((i, defn_of(cur, c)) for i, c in enumerate(zone_of(cur, "deck", me)) if c not in hid)
    key = (h, pinned, tuple(sorted(ctr.items())), tuple(sorted(dn + str(tp) for dn, tp in mana_pairs(cur))))
    if d["kind"] not in QUIET_KINDS:
        key += (d["kind"], tuple(tuple(x.get("keys", ())) for x in cur.log[-3:]))
    return seen_key(key)


def search(root: Engine, goal, me: int, width: int, hz: int, branches: int, rnd: random.Random, opp_policy, known=(), max_cands: int = 6,
           max_depth: int = 80) -> dict:
    """root（自分の決定待ち、決定化済み）からの木。{"edges": [(手, 期待値)] 良い順, "plan": 最良の手の先の手順, "nodes"}。"""
    w, ts = Weights(), _Settler(me, opp_policy, hz)
    N = [_N(None, 0.0, ())]
    layer = [(0, root.clone())]
    seen: dict = {}
    used, cut = 0, 0

    def solved(i):
        while i is not None:
            if N[i].sure:
                return True
            i = N[i].up
        return False

    def mark(i):
        """節 i の手の1つがどの枝でも届くなら sure。親へ伝える。"""
        while i is not None and not N[i].sure:
            if not any(all(N[c].sure for _, c in cs) for _, cs in N[i].edges):
                return
            N[i].sure = True
            i = N[i].up

    for _ in range(max_depth):
        nxt = TopK(width)
        for li in range(len(layer)):
            ni, cur = layer[li]
            layer[li] = None
            if solved(ni):
                continue
            d = ts._settle(cur)
            if d is None:
                continue
            k = _key(cur, d, me, known)
            if k in seen:
                N[ni].alias = seen[k]
                continue
            seen[k] = ni
            base = len(cur.log)
            for ch in chance.merge_hidden(cur, d, candidates(cur, d, w, max_cands), me, known):
                kids = []
                for p, child, cd in chance.step(cur, ch, me, ts._settle, branches, rnd, known):
                    used += 1
                    own = N[ni].keys + tuple(tuple(x["keys"]) for x in child.log[base:] if x["p"] == me)
                    node = _N(ni, 0.0, own)
                    kids.append((p, len(N)))
                    N.append(node)
                    if goal.met(child) and turn_of(child) <= hz:
                        node.h = node.v = 1.0 + SPEED_W * (hz - turn_of(child))
                        node.sure = True
                        continue
                    if result_of(child) is not None:
                        continue
                    sc = priority(child, me, w) + GOAL_W * goal.fraction(child)
                    node.h = node.v = MISS_W * min(1.0, max(0.0, 0.25 + sc / (2 * GOAL_W)))
                    if cd is not None:
                        light(child)
                        nxt.push(sc, len(N) - 1, (len(N) - 1, child))
                N[ni].edges.append((ch, kids))
                if all(N[c].sure for _, c in kids):
                    mark(ni)
                    break
        if N[0].sure or not nxt:
            break
        cut += nxt.n > width
        layer = [x for _, _, x in nxt.items()[:width]]
    for _ in range(3):      # 値を葉から根へ。同じ局面への参照（alias）は番号の順に並ばないので数回なぞる
        for n in reversed(N):
            if n.alias is not None:
                n.v = N[n.alias].v
            elif n.edges:
                n.v = max(sum(p * N[c].v for p, c in cs) for _, cs in n.edges)
    edges = sorted(((ch, sum(p * N[c].v for p, c in cs), cs) for ch, cs in N[0].edges), key=lambda x: -x[1])
    plan: tuple = ()
    if edges:                # 最良の手から、偶然の枝は一番確からしい方へたどった手順
        i, hop = max(edges[0][2])[1], 0
        while hop < 200:
            n = N[i]
            plan = plan if n.alias is not None else n.keys
            if n.alias is not None or not n.edges:
                break
            i = max(max(n.edges, key=lambda e: sum(p * N[c].v for p, c in e[1]))[1])[1]
            hop += 1
    return {"edges": [(ch, v) for ch, v, _ in edges], "plan": plan, "nodes": used, "cut": cut}


def fair_reach_dist(eng: Engine, goal, me: int = 0, width: int = 60, horizon: int = 2, branches: int = 3, max_turn: int = 8, seed: int = 0,
                    opp_policy=None, known=(), max_cands: int = 6, commit: bool = False) -> dict:
    """公平版の M 到達（分布方式）。戻り値は abreach.fair_reach と同じ {"reached", "turn", "nodes", "engine"/"last"} に searches・kept を足した物。
    commit: 見えない札が新しく見えるまでは、前の探索で見つけた手順を続ける（引き直しで計画がぶれるのを防ぎ、探索の回数を減らす）。"""
    opp_policy = opp_policy or charge_only_policy
    ts = _Settler(me, opp_policy, max_turn)
    eng = eng.clone()
    used = k = searches = kept = 0
    plan: list = []
    plan_hid = None
    while True:
        d = ts._settle(eng)
        info = {"nodes": used, "searches": searches, "kept": kept}
        if goal.met(eng) and turn_of(eng) <= max_turn:
            return {"reached": True, "turn": turn_of(eng), "engine": eng, **info}
        if d is None or result_of(eng) is not None:
            return {"reached": False, "turn": None, "last": eng, **info}
        k += 1
        hid = tuple(tuple(x) for x in hidden_cids(state_of(eng), me, known).values())
        avail = {o["key"] for o in d["options"]}
        if commit and plan and hid == plan_hid and all(x in avail for x in plan[0]):
            eng.answer_by_keys(list(plan.pop(0)))
            kept += 1
            continue
        e = eng.clone()
        inject_state(e, determinize(state_of(eng), me, seed * 1_000_003 + k * 1009, known))   # 真の並びを捨てる（枝の代表と、分けない札にだけ使う）
        cs = chance.merge_hidden(e, d, candidates(e, d, Weights(), max_cands), me, known)
        if len(cs) == 1:
            eng.answer(cs[0])
            continue
        r = search(e, goal, me, width, min(turn_of(eng) + horizon, max_turn), branches, random.Random(seed * 7_368_787 + k), opp_policy, known, max_cands)
        used += r["nodes"]
        searches += 1
        plan, plan_hid = [list(x) for x in r["plan"][1:]], hid
        eng.answer(r["edges"][0][0] if r["edges"] else cs[0])
