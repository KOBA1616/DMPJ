"""到達目標の共通型（2026-12-15 監査 API-3）: 探索（search.reachsearch.reach_target / abreach.fair_reach）が受け取る目標は
met(eng)->bool と fraction(eng)->float を持つ物なら何でもよい。M（MinimalGoal）・複数の別M/M'候補（AnyGoal）・勝ち（WinGoal）を同じ型で渡す。"""
from __future__ import annotations

from typing import Protocol, Sequence

from .reach_bound import AnyGoal, MinimalGoal  # noqa: F401  （定義元は reach_bound。ここから共通の名前で使う）


class Goal(Protocol):
    def met(self, eng) -> bool: ...
    def fraction(self, eng) -> float: ...


class WinGoal:
    """自分(me)の勝ち。M を経由せず「4T以内の勝ち」を直接の目標にする探索（V2）用。fraction は相手の盾を割った割合（導きだけ。届く判定は met）。"""

    def __init__(self, me: int = 0):
        self.me = me

    def met(self, eng) -> bool:
        return (eng.s.result or {}).get("winner") == self.me

    def fraction(self, eng) -> float:
        if self.met(eng):
            return 1.0
        sh = len(eng.zlist("shield", 1 - self.me))
        return max(0.0, (5 - sh) / 5) * 0.5   # 盾5枚前提の目安（勝ちそのものより必ず低くなる）


def entry_goals(items: Sequence) -> tuple[list, AnyGoal]:
    """入口名（または LoopSpec）の並びから、(LoopSpec の組, どれかに届けば到達の AnyGoal)。AnyGoal.goals[i] が items[i] に対応する。"""
    from . import loop_entry as L
    lss = [L.load(x) if isinstance(x, str) else x for x in items]
    return lss, AnyGoal([MinimalGoal(ls) for ls in lss])
