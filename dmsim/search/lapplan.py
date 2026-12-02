"""札の名前なしの周の発見: 置換表つきの全列挙で「清潔な周」を拾い、資源の差分で種類に分け（結果に効かない選択は
同じ種類にまとまる）、資源の算術（compose.plan_cycle）で周の列を組み、エンジンで1周ずつ再生して確かめる。

人が手順（誘発順・置換を受ける番号・選ぶ札）を書く必要はない。札の名前・効果の名前は使わない。
清潔な周 = 同じ起点をもう一度選べる・場が起点を含む・起点に1枚だけある墓地の札が残る・相手のシールドを割らない。
資源 = 山札の枚数と穴埋め（必要な札以外の墓地の枚数）。"""
from __future__ import annotations

from . import compose as C


def _ctx(eng, player: int):
    g0 = C._gy_multiset(eng, player)
    required = {k for k, v in g0.items() if v == 1}
    fodder = lambda e: sum(v for k, v in C._gy_multiset(e, player).items() if k not in required)
    return required, fodder


def lap_types(eng, origin_key: str, *, player: int = 0, max_nodes: int = 1500, required=None, c0=None) -> list[dict]:
    """起点の1周で行ける清潔な周を、資源の差分（山札・穴埋め）ごとに1つへまとめて返す（手数が短いものを残す）。
    各要素: {clean, delta_deck, delta_fodder, keys, nodes}。"""
    req0, fodder = _ctx(eng, player)
    required = req0 if required is None else required   # 2周目以降は最初の局面で決めた「必要な札」「場」を使う（墓地が変わっても基準を動かさない）
    fodder = lambda e, r=required: sum(v for k, v in C._gy_multiset(e, player).items() if k not in r)
    d0, f0 = C.counts(eng, player)["deck"], fodder(eng)
    c0 = C.core(eng, player) if c0 is None else c0
    sh0 = len(eng.zlist("shield", 1 - player))
    mv, nodes = C.enumerate_moves_bf(eng, origin_key, player=player, max_nodes=max_nodes)
    best: dict[tuple, dict] = {}
    for m in mv:
        e = m["eng"]
        if not (m.get("again") and C.superset(m["core"], c0) and required <= set(C.kinds(e, "graveyard", player))
                and len(e.zlist("shield", 1 - player)) >= sh0):
            continue
        t = {"clean": True, "delta_deck": m["counts"]["deck"] - d0, "delta_fodder": fodder(e) - f0, "keys": m["keys"], "nodes": nodes}
        k = (t["delta_deck"], t["delta_fodder"])
        if k not in best or len(t["keys"]) < len(best[k]["keys"]):
            best[k] = t
    return sorted(best.values(), key=lambda t: (-t["delta_deck"], -t["delta_fodder"]))


def discover_cycle(eng, origin_key: str, *, player: int = 0, max_nodes: int = 1500, rounds: int = 2, required=None) -> dict:
    """周の種類を集め、plan_cycle で起点以上に戻る周の列を組み、実際の局面で rounds 回まわして確かめる。
    戻り: {kind: infinite|none, types, plan, moves(周ごとの選択列), decks, deltas}。"""
    required0, fodder = _ctx(eng, player)
    required = required0 if required is None else frozenset(required)   # 必要部品は最小盤面Mの墓地の要求を渡せる（既定は、いまの墓地に1枚だけの札）
    fodder = lambda e, r=required: sum(v for k, v in C._gy_multiset(e, player).items() if k not in r)
    d0, f0, c0 = C.counts(eng, player)["deck"], fodder(eng), C.core(eng, player)
    types = lap_types(eng, origin_key, player=player, max_nodes=max_nodes, required=required)
    out = {"kind": "none", "types": [(t["delta_deck"], t["delta_fodder"]) for t in types], "plan": [], "moves": [], "decks": [d0], "deltas": []}
    solo = next((t for t in types if t["delta_deck"] >= 0 and t["delta_fodder"] >= 0), None)   # 1種類で資源が減らない周は、それだけで回せる
    plan = {"types": [solo]} if solo else C.plan_cycle(types, d0, f0)
    if plan is None:
        return out
    seq = [(t["delta_deck"], t["delta_fodder"]) for t in plan["types"]]
    rounds = max(rounds, 3) if solo else rounds
    out["plan"] = seq
    cur, moves = eng, []
    for _ in range(rounds):
        for want in seq:   # 局面が変わるので、周ごとに今の局面から同じ種類の周を求め直して再生する
            ts = lap_types(cur, origin_key, player=player, max_nodes=max_nodes, required=required, c0=c0)
            t = next((x for x in ts if (x["delta_deck"], x["delta_fodder"]) == want), None)
            r = C.replay(cur, origin_key, t["keys"], player=player) if t else None
            if r is None or r[1] not in ("attack", "main"):
                return out
            e = r[0]
            if e.advance() is None:
                return out
            cur = e
            moves.append(t["keys"])
            out["decks"].append(C.counts(e, player)["deck"])
    out["moves"], out["deltas"] = moves, [b - a for a, b in zip(out["decks"], out["decks"][1:])]
    fn = len(seq)
    if out["decks"][-1] >= d0 and fodder(cur) >= f0 and out["decks"][fn] >= d0:
        out["kind"] = "infinite"
    return out
