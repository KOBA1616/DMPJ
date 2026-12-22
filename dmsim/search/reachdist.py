"""公平な M 到達の分布方式（試作）。引く・めくる・盾から来る札をその場ごとに確率で分け、手を期待値で比べる。

- 層ごとのビーム（reachsearch.reach_target と同じ候補・点数・重複除外）で木を広げ、見えない札が新しく見えた所は search.chance.step で
  確率つきの枝に分ける。木の値は、自分の選択では最大、偶然の枝では確率の重みつき平均。届いた局面は 1＋早さ、届かなければ「後で届く確率」の見積もり later（充足率と残りターンの関数、デッキによらない1つの式）。
- 札が見える前の手は、どの枝でも共通の1つの手として比べる。仮の山札の並びを知っている前提の手（並びごとに違う手）は選べない。
- 札の名前・デッキ・コンボには依らない。判定は真の局面で goal.met。"""
from __future__ import annotations

import math
import random

from ..engine import Engine
from ..engine.loop import abstract
from ..engine.view import active_of, defn_of, inject_state, mana_pairs, result_of, state_of, turn_of, zone_of
from . import chance
from .bestfirst import TopK, _Settler, light, priority, seen_key
from .infoset import determinize, hidden_cids
from .leaf_eval import Weights
from .reachsearch import GOAL_W, QUIET_KINDS
from .turn import candidates, charge_only_policy

SPEED_W = 0.02      # 1ターン早く届くごとの上乗せ
LATE = 0.3          # 締め切りのターンに着く到達の値（worth）。測定で勝てた割合は、1ターン前までに着いた局の約4分の1だった（docs §5.2）
TIE_W = 0.002       # 見積もりが同じ局面の順を、従来の点数（priority）で付けるための小さな重み
# 残りの自分ターン k ごとの (a, b)。測定対象でない8デッキ×16局（seed 1000〜1015、決定化1×180）で、自分のターンの始めの充足率と
# その局が届いたかをロジスティック回帰した値（2026-12-22、docs/dcg-ai-survey-20261222.md §5）。デッキ別の値は持たない
LATER = ((0.0, 0.0), (-2.3, 0.2), (-0.6, 1.65), (-1.0, 0.5))


def later(frac: float, k: int) -> float:
    """今のターンで届かなかった時、残る自分のターンが k 回・充足率が frac なら、後で届く確率の見積もり。k=0 は 0。"""
    if k <= 0:
        return 0.0
    a, b = LATER[min(k, len(LATER) - 1)]
    return 1.0 / (1.0 + math.exp(-(a - b * (1.0 - frac))))


def worth(k: int, late: float) -> float:
    """自分のターンが k 回残った状態で M に着くことの値。残りが無い（締め切りのターンに着く）到達は late、1回以上残れば 1。
    M に着いてから勝つまでには、周を回すマナと手番が要る。着いた局のうち勝てる割合は、着くのが早いほど高い。"""
    return 1.0 if k > 0 else late


def own_left(eng, me: int, last: int) -> int:
    """今のターンより後、締め切り last までに来る自分のターンの数。"""
    t = turn_of(eng)
    mine = t % 2 if active_of(eng) == me else (t + 1) % 2
    return sum(1 for x in range(t + 1, last + 1) if x % 2 == mine)


class _N:
    __slots__ = ("up", "edges", "h", "v", "alias", "keys", "sure")

    def __init__(self, up, h, keys):
        self.up, self.h, self.v, self.keys = up, h, h, keys   # up: 親の番号 / keys: ここまでの自分の手の鍵（手順の持ち越し用）
        self.edges: list = []                                  # [(手, [(確率, 子の番号)])]
        self.alias = None                                      # 同じ局面の先に見つかった節
        self.sure = False                                      # どの枝でも届く


def _key(cur, d, me: int, pins: frozenset) -> bytes:
    """重複除外の鍵。山札の並びは見えないので入れず、位置が分かっている札 pins（探索の始めに見えていた自分の山札の札）だけを入れる。"""
    h, ctr = abstract(cur, "in_turn")
    pinned = tuple((i, defn_of(cur, c)) for i, c in enumerate(chance._ids(cur, "deck", me)) if c in pins) if pins else ()
    key = (h, pinned, tuple(sorted(ctr.items())), tuple(sorted(dn + str(tp) for dn, tp in mana_pairs(cur))))
    if d["kind"] not in QUIET_KINDS:
        key += (d["kind"], tuple(tuple(x.get("keys", ())) for x in cur.log[-3:]))
    return seen_key(key)


def search(root: Engine, goal, me: int, width: int, hz: int, branches: int, rnd: random.Random, opp_policy, known=(), max_cands: int = 6,
           last: int | None = None, max_depth: int = 80, late: float = 1.0) -> dict:
    """root（自分の決定待ち、決定化済み）からの木。{"edges": [(手, 期待値)] 良い順, "plan": 最良の手の先の手順, "nodes"}。
    late: 締め切りのターンに着く到達の値（worth）。1.0 は早い到達と同じ値。"""
    w, ts = Weights(), _Settler(me, opp_policy, hz)
    last = hz if last is None else last        # 締め切りの通しターン（hz は先読みの範囲）
    N = [_N(None, 0.0, ())]
    layer = [(0, root.clone())]
    seen: dict = {}
    hid = set(hidden_cids(state_of(root), me, known)[me])
    pins = frozenset(c for c in zone_of(root, "deck", me) if c not in hid)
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
            k = _key(cur, d, me, pins)
            if k in seen:
                N[ni].alias = seen[k]
                continue
            seen[k] = ni
            base = len(cur.log)
            for ch in chance.merge_hidden(cur, d, candidates(cur, d, w, max_cands)):
                kids = []
                for p, child, cd in chance.step(cur, ch, me, ts._settle, branches, rnd, known):
                    used += 1
                    own = N[ni].keys + tuple(tuple(x["keys"]) for x in child.log[base:] if x["p"] == me)
                    node = _N(ni, 0.0, own)
                    kids.append((p, len(N)))
                    N.append(node)
                    if goal.met(child) and turn_of(child) <= hz:
                        g = worth(own_left(child, me, last), late)
                        node.h = node.v = g + SPEED_W * (hz - turn_of(child))
                        node.sure = g >= 1.0          # 値の低い到達では打ち切らず、もっと早い到達を探し続ける
                        continue
                    if result_of(child) is not None:
                        continue
                    pr, fr = priority(child, me, w), goal.fraction(child)
                    sc = pr + GOAL_W * fr
                    lk = own_left(child, me, last)
                    node.h = node.v = later(fr, lk) * (worth(lk - 1, late) + worth(1, late)) / 2 + TIE_W * (fr + math.tanh(pr / GOAL_W))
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


def fair_reach_dist(eng: Engine, goal, me: int = 0, width: int = 30, horizon: int = 1, branches: int = 3, max_turn: int = 8, seed: int = 0,
                    opp_policy=None, known=(), max_cands: int = 6, commit: bool = True, late: float = LATE) -> dict:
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
        cs = chance.merge_hidden(e, d, candidates(e, d, Weights(), max_cands))
        if len(cs) == 1:
            eng.answer(cs[0])
            continue
        r = search(e, goal, me, width, min(turn_of(eng) + horizon, max_turn), branches, random.Random(seed * 7_368_787 + k), opp_policy, known, max_cands,
                   last=max_turn, late=late)
        used += r["nodes"]
        searches += 1
        plan, plan_hid = [list(x) for x in r["plan"][1:]], hid
        eng.answer(r["edges"][0][0] if r["edges"] else cs[0])
