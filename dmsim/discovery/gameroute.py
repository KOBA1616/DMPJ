"""到達した局から経路を作る（2026-12-13）: reach_bound（山札可視の試験探索）で「開幕から入口 M に着いた局」を再生し、
自分の各ターン終わりの M の部品の置き場所（場・墓地・手札・マナ）を集計して、大局観が読む経路(data/loops/route 形)の段にする。
札名の決め打ちなし。部品 = 入口 LoopSpec.minimal が名指す札。段 = 「到達局の半数以上でそのターン終わりに満たしていた述語」（のターンまでに増えた分だけ）。
  snapshots(rules, game, parts) -> {自分のターン: {(札, ゾーン): 枚数}}
  route_from_games(rules, games, ls, name) -> route dict（段の述語は {zone, match:{name}, n}）
  coverage(route, snaps) で各局が段をどこまで満たしたか。"""
from __future__ import annotations

from collections import Counter, defaultdict

from ..base.loopspec import Pred
from ..search.turn import own_turn

ZONES = ("bz", "graveyard", "hand", "mana")


def parts_of(ls) -> list[str]:
    seen = []
    for p in ls.minimal:
        n = p.match.get("name")
        if p.owner == 0 and n and n not in seen:
            seen.append(n)
    return seen


def _board(eng, parts) -> dict:
    out = Counter()
    for z in ZONES:
        for c in eng.s.zones[z][0]:
            d = eng.s.cards[c].defn
            if d in parts:
                out[(d, z)] += 1
    return dict(out)


def snapshots(rules, game: dict, parts: list[str]) -> dict:
    """局の記録を1手ずつ再生し、自分の各ターンの終わり（次のターンに入る直前）の部品の置き場所を返す。"""
    rec = game["record"]
    fp = rec.get("first_player", 0)
    from ..engine import Engine
    eng = Engine.new_game(rules, rec["decks"], rec["seed"], fp)
    snaps, last_t, last_board = {}, None, {}
    for entry in rec["log"]:
        d = eng.advance()
        if d is None:
            break
        t = own_turn(eng, 0)
        if last_t is not None and t != last_t:
            snaps[last_t] = last_board
        last_t = t
        eng.answer(entry["choice"])
        last_board = _board(eng, parts)
    eng.advance()
    if last_t is not None:
        snaps[last_t] = _board(eng, parts)
    return snaps


def route_from_games(rules, games: list[dict], ls, name: str, entry: str | None = None, *, quorum: float = 0.5, weight: float = 100.0, snaps_list=None) -> dict:
    parts = parts_of(ls)
    snaps_list = snaps_list or [snapshots(rules, g, parts) for g in games]
    n = max(len(snaps_list), 1)
    turns = sorted({t for s in snaps_list for t in s})
    stages, prev = [], {}
    for t in turns:
        agree = {}
        keys = {k for s in snaps_list for k in s.get(t, {})}
        for k in keys:
            vals = sorted((s.get(t, {}).get(k, 0) for s in snaps_list), reverse=True)
            q = vals[min(int(n * quorum), n - 1) - 0 if n * quorum >= 1 else 0]   # 半数以上が満たす最大枚数
            if q > 0 and k[1] in ("bz", "graveyard"):
                agree[k] = q
        if agree and agree != prev:   # 前の段と同じ顔ぶれなら足さない
            stages.append({"name": f"{t}ターン目終わりに部品(到達局の多数)", "weight": weight,
                           "all": [{"zone": z, "match": {"name": c}, "n": q} for (c, z), q in sorted(agree.items())]})
            prev = agree
    stages.append({"name": "入口", "weight": 3 * weight, "entry": entry or ls.name})
    return {"name": name, "generated": "gameroute.route_from_games", "stages": stages}
