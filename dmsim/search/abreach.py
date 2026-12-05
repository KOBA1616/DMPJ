"""AB-MCTS 風の到達探索（試作、既定は無効。notes/ab-mcts-review-20261203.md §5 優先2）。

reachsearch.reach_target（層ごとの幅固定ビーム）と同じ目標・同じ重複除外・同じ点数（priority + GOAL_W*充足率）で、
層一括ではなく木で探す。各ノードに「次の未展開の手を開く」架空の子 GEN を置き、根から下りながら
「既存の子のどれか」と GEN をトンプソン抽出で比べる（幅と深さを動的に配分）。候補は有限個で決定的なので、GEN は
progressive widening（候補を点数順に1つずつ開く）と同じ。ノード評価は決定的なので、ノイズ幅は訪問回数で縮む項で与える。
予算は ノード数（max_nodes）と秒（max_sec）の両方で切る。"""
from __future__ import annotations

import math
import random
import time

from ..engine import Engine
from ..engine.loop import abstract
from ..engine.view import defn_of, result_of, tapped_of, turn_of, zone_of
from .bestfirst import _Settler, priority
from .leaf_eval import Weights
from .reachsearch import GOAL_W, QUIET_KINDS, ReachResult, _quiet, board_met, fraction
from .turn import candidates, charge_only_policy


class _Node:
    __slots__ = ("eng", "d", "score", "pend", "kids", "n", "best", "dead", "parent")

    def __init__(self, eng, d, score, parent=None):
        self.eng, self.d, self.score, self.parent = eng, d, score, parent
        self.pend = None          # 未展開の手（点数順）。最初に GEN が選ばれた時に作る
        self.kids: list[_Node] = []
        self.n = 0                # この部分木を通った回数
        self.best = score         # 部分木の最大点
        self.dead = False         # これ以上開けない（候補なし・終局・重複）


def _key(cur, d):
    h, ctr = abstract(cur, "in_turn")
    deck_order = tuple(defn_of(cur, c) for c in zone_of(cur, "deck", 0))
    key = (h, deck_order, tuple(sorted(ctr.items())),
           tuple(sorted(defn_of(cur, x) + str(tapped_of(cur, x)) for p in (0, 1) for x in zone_of(cur, "mana", p))))
    if d["kind"] not in QUIET_KINDS:
        key += (d["kind"], tuple(tuple(x.get("keys", ())) for x in cur.log[-3:]))
    return key


def reach_target_ab(eng: Engine, target: dict, me: int = 0, max_nodes: int = 20000, max_sec: float | None = None,
                    max_turn: int = 6, w: Weights | None = None, opp_policy=None, prio=None, settled: bool = False,
                    goal=None, seed: int = 0, sigma: float = 0.25, max_cand: int = 6) -> ReachResult:
    """reach_target と同じ戻り値。nodes は子を作った回数（reach_target の nodes と同じ数え方）。"""
    w = w or Weights()
    prio = prio or priority
    rng = random.Random(seed)
    ts = _Settler(me, opp_policy or charge_only_policy, max_turn)
    met = (lambda e: goal.met(e)) if goal is not None else (lambda e: board_met(e, me, target))
    frac = (lambda e: goal.fraction(e)) if goal is not None else (lambda e: fraction(e, me, target))
    t0 = time.time()
    root_e = eng.clone()
    d = ts._settle(root_e)
    if met(root_e) and _quiet(d, settled):
        return ReachResult(True, 0, root_e, turn_of(root_e), 1.0)
    if d is None or result_of(root_e) is not None:
        return ReachResult(False, 0, None, None, frac(root_e))
    root = _Node(root_e, d, 0.0)
    seen = {_key(root_e, d)}
    nodes, best_fr = 0, 0.0
    lo, hi = 0.0, 1.0           # 点数の正規化（これまでの最小・最大）

    def norm(x):
        return (x - lo) / (hi - lo) if hi > lo else 0.5

    while nodes < max_nodes and not root.dead and (max_sec is None or time.time() - t0 < max_sec):
        path, cur = [root], root
        while True:
            if cur.pend is None:
                cs = candidates(cur.eng, cur.d, w, max_cand)
                cur.pend = list(cs)
            arms = [(c, norm(c.best) + rng.gauss(0, sigma / math.sqrt(c.n + 1))) for c in cur.kids if not c.dead]
            gen = None
            if cur.pend:
                prior = max([norm(cur.score)] + [norm(c.best) for c in cur.kids])   # 手を増やす価値 ≒ 今ある最良に並ぶ見込み
                gen = prior + rng.gauss(0, sigma / math.sqrt(len(cur.kids) + 1))
            if gen is None and not arms:
                cur.dead = True
                break
            if arms and (gen is None or max(a[1] for a in arms) >= gen):
                cur = max(arms, key=lambda a: a[1])[0]
                path.append(cur)
                continue
            ch = cur.pend.pop(0)
            nodes += 1
            child = cur.eng.clone()
            child.answer(ch)
            cd = ts._settle(child)
            if met(child) and _quiet(cd, settled):
                return ReachResult(True, nodes, child, turn_of(child), 1.0)
            if result_of(child) is not None:
                break
            fr = frac(child)
            best_fr = max(best_fr, fr)
            if cd is None:       # 打ち切り（ターン超過など）: 展開はしないが充足率は記録（reach_target と同じ）
                break
            sc = prio(child, me, w) + GOAL_W * fr
            lo, hi = (sc, sc) if nodes == 1 else (min(lo, sc), max(hi, sc))
            k = _key(child, cd)
            if k in seen:
                break
            seen.add(k)
            nd = _Node(child, cd, sc, cur)
            cur.kids.append(nd)
            for p in path + [nd]:
                p.n += 1
                p.best = max(p.best, sc)
            break
        else:
            pass
        if not cur.pend and not any(not c.dead for c in cur.kids):
            cur.dead = True
        # 親へ「開き切った」を伝える
        for p in reversed(path):
            if not p.pend and all(c.dead for c in p.kids):
                p.dead = True
    return ReachResult(False, nodes, None, None, best_fr)
