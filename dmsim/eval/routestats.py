"""経路ごと・段ごとの対局の集計（S4）: 対局を回して RoutePortfolio の集計（到達数・勝ち数・勝ちターン）を増やし、書き戻す。
選ぶ側（dmsim/plan/portfolio.py）はこの集計から重みを作り直す。集計は足し込みなので、回すほど経路の選びが実測に寄る。"""
from __future__ import annotations

from ..plan.portfolio import RoutePortfolio
from ..play_api import play_cheat
from . import lockcheck  # noqa: F401  ロック判定役の登録（play_game の既定）


def measure_routes(rules, deck, opp_deck, seeds, portfolio: RoutePortfolio, *, max_turn: int = 4, budget: int = 200,
                   save: bool = True, stats_path=None, **kw) -> list[dict]:
    """seeds の各局を回し、経路ごとの最高到達段と勝ちを集計に足す。戻り値は局ごとの {seed, won_turn, best}。"""
    rows = []
    for sd in seeds:
        tr = portfolio.tracker()
        res, eng = play_cheat(rules, deck, opp_deck, sd, max_turn=max_turn, budget=budget, on_turn=tr.on_turn, **kw)
        won = res.kill_turn if (res.kill_turn is not None and not res.lost) else None
        tr.finish(won)
        rows.append({"seed": sd, "won_turn": won, "best": dict(tr.best)})
    if save:
        portfolio.save(*( [stats_path] if stats_path else []))
    return rows
