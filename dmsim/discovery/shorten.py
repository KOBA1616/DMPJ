"""勝ち手順（台本）の自動短縮（試作、2026-12-14）。

M から勝つまでの台本を、手順実行器で試しながら削る（ddmin 型）。台本から一部の手を抜いても、基準の局で
(1) 手順どおりに勝つ、(2) 勝つターンが元より遅くならない、を満たす限り抜く。台本が短くなると、M に着いてから
残りターンで打ち切れる手が増える。入口・証明書に依存しない汎用の手順（サガ専用ではない）。

  r = shorten(rules, ls, cert, script, ref_seeds)   # {"script": 短くした台本, "before", "after", "win_turn_before", "win_turn_after", "tests"}
"""
from __future__ import annotations

from ..eval import executor as X


def _score(rules, ls, cert, script, seeds, max_turn, opp_level):
    """台本を基準の局で実行して (手順どおりに勝った局数, 勝った局の自分のターンの合計)。"""
    wins = turns = 0
    for sd in seeds:
        o = X.execute(rules, ls, cert, script, sd, max_turn=max_turn, opp_level=opp_level, check_loop=False, wait=False)
        if o["procedural"]:
            wins += 1
            turns += o["win_turn"]
    return wins, turns


def shorten(rules, ls, cert, script: list, ref_seeds, *, max_turn: int = 4, opp_level: int = 1, max_tests: int = 400) -> dict:
    ref_seeds = list(ref_seeds)
    w0, t0 = _score(rules, ls, cert, script, ref_seeds, max_turn, opp_level)
    cur, tests = list(script), 1
    if w0 == 0:
        return {"script": cur, "before": len(script), "after": len(cur), "wins": 0, "tests": tests, "note": "元の台本が基準の局で勝てない"}
    chunk = max(1, len(cur) // 2)
    while chunk >= 1 and tests < max_tests:
        i = 0
        while i < len(cur) and tests < max_tests:
            cand = cur[:i] + cur[i + chunk:]
            w, t = _score(rules, ls, cert, cand, ref_seeds, max_turn, opp_level)
            tests += 1
            if w >= w0 and t <= t0:   # 勝つ局数が減らず、ターンも増えない
                cur = cand
            else:
                i += chunk
        chunk //= 2
    return {"script": cur, "before": len(script), "after": len(cur), "wins_before": w0, "turns_before": t0,
            "wins_after": _score(rules, ls, cert, cur, ref_seeds, max_turn, opp_level)[0], "tests": tests}
