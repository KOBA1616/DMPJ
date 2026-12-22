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

    def __init__(self, me: int = 0, deck_progress: bool = False):
        self.me = me
        self.deck_progress = deck_progress   # True: 山札が減った割合(自分・相手のどちらか大きい方)も導きに足す。山札を引き切って勝つ筋(山札切れ・シャコガイル)へ導く

    def met(self, eng) -> bool:
        return (eng.s.result or {}).get("winner") == self.me

    def fraction(self, eng) -> float:
        if self.met(eng):
            return 1.0
        sh = len(eng.zlist("shield", 1 - self.me))
        v = max(0.0, (5 - sh) / 5) * 0.5   # 盾5枚前提の目安（勝ちそのものより必ず低くなる）
        if self.deck_progress:
            v = max(v, 0.5 * max(1 - len(eng.zlist("deck", 0)) / 40, 1 - len(eng.zlist("deck", 1)) / 40))
        return v


def entry_goals(items: Sequence, *, start_moves: int = 0, certs: dict | None = None, soft: float = 0.0) -> tuple[list, AnyGoal]:
    """入口名（または LoopSpec）の並びから、(LoopSpec の組, どれかに届けば到達の AnyGoal)。AnyGoal.goals[i] が items[i] に対応する。
    start_moves≠0: M の到達に「同じターンに証明書の起点から最初の手を打てる」ことを足す（reach_bound.MinimalGoal）。証明書は certs（入口名 → 証明書）、
    無ければ登録簿（discovery.killrate.auto_entries）から入口名で引く。"""
    from . import loop_entry as L
    lss = [L.load(x) if isinstance(x, str) else x for x in items]
    if not start_moves:
        return lss, AnyGoal([MinimalGoal(ls) for ls in lss])
    names = [x if isinstance(x, str) else x.name for x in items]
    certs = entry_certs(names, certs)
    return lss, AnyGoal([MinimalGoal(ls, start_moves=start_moves, cert=certs.get(n), soft=soft) for ls, n in zip(lss, names)])


def entry_certs(names: Sequence[str], certs: dict | None = None) -> dict:
    """入口名 → 証明書。certs に無い入口は登録簿（entries → rejected の順）で入口名が同じ行の証明書（moves のあるもの）を引く。"""
    certs = {k: v for k, v in (certs or {}).items() if v and v.get("moves")}   # 手の記録の無い証明書は無いものとして登録簿で引き直す
    if any(not certs.get(n) for n in names):   # discovery.killrate.auto_entries と同じ引き方の簡易版（S5 を import しない）
        from ..base import registry
        reg = registry.load()
        for kind in ("entries", "rejected"):
            for row in reg[kind]:
                n = registry.entry_name(row)
                c = row.get("certificate") or None
                if n in names and not certs.get(n) and c and c.get("moves"):
                    certs[n] = c
    return certs
