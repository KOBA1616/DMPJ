"""到達探索 reach_target のビームを Rust の中だけで回す口（試作。DMSIM_RUST_BEAM=1 で有効、既定は無効）。

結果（手順・点数・ノード数・到達）は Python のビームと同じ。使えない条件が1つでもあれば None を返し、呼び出し側が Python で探す:
Rust のエンジンで動いていない局、目標が MinimalGoal（証明書なし）以外、順位づけ・相手役・並べ替えの差し替え、予約枠や複数到達の収集、
探索の途中で Rust が扱えない語彙に当たった時。見えない札の扱い（決定化・分布の分岐）は fair_reach 側のまま変えない。"""
from __future__ import annotations

import json
import os

_STATE: dict = {}


def enabled() -> bool:
    return os.environ.get("DMSIM_RUST_BEAM", "0") == "1"


def _state_defns(rules) -> set[str]:
    k = id(rules)
    if k not in _STATE or _STATE[k][0] is not rules:
        _STATE[k] = (rules, {d for d, c in rules.cards.items() if c.abilities and any(a["kind"] == "state" for a in c.abilities)})
    return _STATE[k][1]


_FREE: dict = {}


def _has_free(rules, defn: str) -> bool:
    """無償で出す・唱える選択肢を作る語彙（G・ゼロ free_if、cast_free 許可、allow の free 指定）を持つ札か。
    Python の順位づけは、マナに置く札を選ぶ時に、今無償で出せる札を後回しにする（turn.CHARGE_KEEP_FREE）。Rust 側にはこの項が無いので、
    1枚でもあれば Python で探す。2026-12-23 時点で Rust が扱う札 6,217 種には1枚も無い（tests/test_rust_beam.py で確かめる）。"""
    import dataclasses
    d = rules.cards[defn]
    if defn not in _FREE or _FREE[defn][0] is not d:
        def walk(x):
            if isinstance(x, dict):
                return bool(x.get("free") or x.get("free_if")) or any(walk(v) for v in x.values())
            return any(map(walk, x)) if isinstance(x, (list, tuple)) else x == "cast_free"
        _FREE[defn] = (d, walk(dataclasses.asdict(d)))
    return _FREE[defn][1]


def _matches(rules, m: dict, defn: str) -> bool:   # eval.loop_entry.count と同じ条件
    d = rules.cards[defn]
    return not (("name" in m and m["name"] not in (defn, d.id)) or ("types" in m and not set(m["types"]) & set(d.types))
                or ("civs" in m and not set(m["civs"]) & set(d.civs)) or ("races" in m and not set(m["races"]) & set(d.races)))


def _goal_spec(eng, goal) -> dict | None:
    f = getattr(goal, "beam_spec", None)     # 目標が「区域ごとの札の枚数」だけで書ける時に、その中身を返す口
    g = f() if f is not None else None
    if g is None:
        return None
    defns = {c.defn for c in eng.s.cards}
    return {"gy_total": g["gy_total"],
            "preds": [{"zones": [p.zone] if p.zone else list(p.zones), "owner": p.owner, "op": p.op, "n": p.n,
                       "defns": sorted(d for d in defns if _matches(eng.rules, p.match, d))} for p in g["preds"]]}


def reach(eng, goal, me: int, width: int, max_depth: int, max_turn: int, w, settled: bool, max_cands: int, best_out):
    """reach_target と同じ (reached, nodes, engine, turn, best_fraction) を返す。使えなければ None。"""
    from ..engine import rustcore
    from . import turn as T
    from .reachsearch import GOAL_W
    if not enabled() or type(eng) is not rustcore.RustEngine or eng._fb is not None or T.default_order_fn() is not None \
            or T.KEEP_HAND is not None or T.ROUTE_WANT is not None or T.DRAWOUT_ORDER() or not hasattr(eng._c, "reach_beam"):
        return None
    if me not in (0, 1) or max_depth < 1 or width < 1:    # Rust 側が想定しない入力
        return None
    if T.CHARGE_KEEP_FREE and any(_has_free(eng.rules, d) for d in {c.defn for c in eng.s.cards}):
        return None
    g = _goal_spec(eng, goal)
    if g is None:
        return None
    spec = {**g, "me": me, "width": width, "max_depth": max_depth, "max_turn": max_turn, "max_cands": max_cands, "settled": settled,
            "state_defns": sorted(_state_defns(eng.rules) & {c.defn for c in eng.s.cards}), "counter_zones": [z for z, d in eng.rules.zones.items() if d["counter"]],
            "goal_w": GOAL_W, "pend_w": 40.0, "own_shield_w": 5.0,
            "weights": {k: getattr(w, k) for k in ("shield", "threat", "mana", "hand", "board", "opp_deck", "deck_danger", "max_mana", "deck_keep")},
            "prev_keys": [list(x.get("keys", ())) for x in eng.log[-3:]]}
    try:
        reached, nodes, best_fr, fin, best = eng._c.reach_beam(json.dumps(spec))
    except (rustcore.dmcore.Unsupported, ValueError):   # 未移植の語彙・不正な手: 最初から Python で探し直す
        return None

    def wrap(core, log):
        return rustcore.RustEngine(eng.rules, eng._base, list(eng.log) + json.loads(log), eng.step_limit, eng.turn_limit, _core=core)._with_base_n(eng._base_n)
    if best_out is not None and best is not None and (not best_out or best[0] > best_out[0][0]):
        best_out[:] = [(best[0], wrap(best[1], best[2]))]
    e = wrap(*fin) if reached else None
    return reached, nodes, e, (e.s.turn if e is not None else None), best_fr
