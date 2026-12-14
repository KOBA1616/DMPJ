"""勝ち切り用の縮約した初期盤面 M' を、勝ち手順（台本）から自動で求める（試作、2026-12-14）。

ループ用の M とは別に、台本の k 手目まで進めた局面を盤面 spec にし（手札・場・墓地・マナ）、
「残りの台本 script[k:] を手順実行器で再生して勝てる」を条件に eval/shrink で札を外す。
残った札の集合が M'（k 手目から手順どおりに勝つ最小の盤面）。どの入口・証明書でも同じ手順で求まる。

  m = derive(rules, ls, cert, script, k)   # {"k", "spec", "spec_min", "size", "size_min", "wins"}
"""
from __future__ import annotations

from ..engine import scenario as sc
from ..eval import executor as X
from ..eval import shrink as S

ZONES = ("hand", "bz", "graveyard", "mana")


def snapshot_spec(eng, me: int = 0) -> dict:
    """エンジン局面から自分の盤面 spec を作る（山札・シールドは入れない。残りは filler で埋まる）。"""
    s = eng.s
    return {"p0": {z: [s.cards[c].defn for c in s.zones[z][me]] for z in ZONES if s.zones[z][me]}, "filler": "T001"}


def _size(spec: dict) -> int:
    return sum(len(v) for v in spec["p0"].values())


def wins_from(rules, ls, cert, script, k, spec, *, max_turn: int = 4, seed: int = 1) -> bool:
    """spec の盤面から script[k:] を手順どおりに実行して勝てるか。"""
    try:
        e = sc.build(rules, {**spec, "seed": seed})
    except (KeyError, StopIteration):
        return False
    r = X.execute(rules, ls, cert, script[k:], seed, max_turn=max_turn, start=e, check_loop=False, wait=False)
    return bool(r["procedural"])


def derive(rules, ls, cert, script, k: int, seed: int = 1, *, max_turn: int = 4) -> dict | None:
    """seed の局で台本を k 手目まで実行した局面から M' を縮約で求める。k 手目まで届かなければ None。"""
    r = X.execute(rules, ls, cert, script, seed, max_turn=max_turn, stop_at=k)
    eng = r.get("engine")
    if eng is None:
        return None
    spec = snapshot_spec(eng)
    cache: dict = {}

    def test(sp):
        key = repr(sp)
        if key not in cache:
            cache[key] = wins_from(rules, ls, cert, script, k, sp, max_turn=max_turn)
        return cache[key]
    test.cache = cache
    ok = test(spec)
    if not ok:
        return {"k": k, "spec": spec, "wins": False, "size": _size(spec)}
    res = S.shrink(spec, test)
    smin = getattr(res, "spec", spec)
    return {"k": k, "spec": spec, "spec_min": smin, "wins": True, "size": _size(spec), "size_min": _size(smin)}
