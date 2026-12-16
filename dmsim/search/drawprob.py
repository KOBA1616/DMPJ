"""見えていない札(山札+シールド)の残り枚数から、入口 M の不足部品を残りの引きで引ける確率を求めて、順位づけに足す。
山札の中身の枚数は公平(見える情報)、並びは見ない。決定化した並びではなく超幾何分布で評価する。"""
from __future__ import annotations
from math import comb

from ..engine.view import turn_of


def p_at_least(m: int, K: int, D: int, k: int) -> float:
    """D枚(うち当たりK枚)からk枚引いて、当たりがm枚以上ある確率。"""
    if m <= 0:
        return 1.0
    if K < m or k < m or D <= 0:
        return 0.0
    k = min(k, D)
    tot = comb(D, k)
    return sum(comb(K, i) * comb(D - K, k - i) for i in range(m, min(K, k) + 1)) / tot


def make_prio(goal, base, count, w: float = 60.0, per_turn: float = 1.5, last_turn: int = 7):
    """base(eng, me, wts) に w*P(不足部品が引ける) を足す順位づけ関数を返す。goal は MinimalGoal 相当(preds を持つ)、count(eng, 述語) は入口の述語の充足数(loop_entry.count)。"""
    need = []
    for p in getattr(goal, "preds", []):
        nm = (p.match or {}).get("name")
        if nm and p.op == ">=":
            need.append((p, nm))

    def prio(eng, me, wts):
        v = base(eng, me, wts)
        if not need:
            return v
        D = len(eng.zlist("deck", me)) + len(eng.zlist("shield", me))
        left = max(0, (last_turn - turn_of(eng)) // 2 + 1)
        k = int(left * per_turn)
        pr = 1.0
        for p, nm in need:
            miss = p.n - count(eng, p)
            if miss <= 0:
                continue
            K = sum(1 for z in ("deck", "shield") for c in eng.zlist(z, me) if _defn(eng, c) == nm)
            pr *= p_at_least(miss, K, D, k)
        return v + w * pr
    return prio


def _defn(eng, c):
    from ..engine.view import defn_of
    return defn_of(eng, c)


def make_keep_prio(goal, base, count, w: float = 30.0):
    """M が墓地に要る札(名前指定)は、墓地の要件が満たされるまでマナに置かない: マナにある分だけ順位を下げる。"""
    keep = []
    for p in getattr(goal, "preds", []):
        nm = (p.match or {}).get("name")
        if nm and p.zone == "graveyard" and p.op == ">=":
            keep.append((p, nm))

    def prio(eng, me, wts):
        v = base(eng, me, wts)
        for p, nm in keep:
            if count(eng, p) < p.n:
                v -= w * sum(1 for c in eng.zlist("mana", me) if _defn(eng, c) == nm)
        return v
    return prio
