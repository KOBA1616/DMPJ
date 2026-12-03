"""学習した価値(V)の汎用版（S4）: デッキに依らない局面の特徴から「早く勝てるか」を線形回帰で学び、順位づけの加点にする。
足切りには使わない（終局では足さない）。部品表（段階目標）を要さないので、登録済み/未登録のデッキで同じに使える。
ラベル = -(勝った自分のターン)、勝てなかった局は -(max_turn+2)。回帰は autofix.valuelearn.fit（標準化リッジ）を共用する。"""
from __future__ import annotations

import json
from pathlib import Path

from ..autofix import valuelearn as VL
from ..engine.view import result_of

NAMES = ["my_shield", "opp_shield", "my_board", "opp_board", "my_hand", "my_mana", "my_deck", "opp_deck", "my_breaks", "loop"]
MODEL_PATH = Path("data/autofix/value_models/_generic.json")


def features(eng, me: int, routes=()) -> list[float]:
    from ..plan.blend import plan_progress
    opp = 1 - me
    mine = eng.bz_tops(me)
    breaks = 0
    for c in mine:
        ch = eng.chars(c)
        if "creature" in ch["types"]:
            breaks += ch["breaks"]
    p = plan_progress(eng, me, routes)
    return [float(len(eng.zlist("shield", me))), float(len(eng.zlist("shield", opp))), float(len(mine)), float(len(eng.bz_tops(opp))),
            float(len(eng.zlist("hand", me))), float(len(eng.zlist("mana", me))), float(len(eng.zlist("deck", me))),
            float(len(eng.zlist("deck", opp))), float(breaks), p["loop"]]


def label(won_turn: int | None, max_turn: int) -> float:
    return -float(won_turn if won_turn is not None else max_turn + 2)


def fit(rows: list[list[float]], lam: float = 3.0, min_rows: int = 60):
    m = VL.fit(rows, lam=lam, min_rows=min_rows)
    return {**m, "names": NAMES} if m else None


def save(model: dict, path=MODEL_PATH) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(model), encoding="utf-8")


def load(path=MODEL_PATH) -> dict | None:
    p = Path(path)
    if not p.exists():
        return None
    m = json.loads(p.read_text(encoding="utf-8"))
    return m if m.get("names") == NAMES else None


def with_model(value_fn, model: dict, mult: float, routes=()):
    """葉の評価に、学習した価値 × mult × SCALE を足す（順位づけの補助。終局では足さない）。"""
    def value(eng, me):
        v = value_fn(eng, me)
        if result_of(eng) is not None:
            return v
        return v + mult * VL.SCALE * VL.score(model, features(eng, me, routes))
    value.routes = getattr(value_fn, "routes", [])
    return value
