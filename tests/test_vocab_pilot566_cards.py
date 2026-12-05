"""語彙パイロット第566弾の実カード parse テスト（ラウンド600で登録）。

arithmetic_count 家族1件:
- dmex17-087 イビルアイ・アドバンテージ（呪文: 自分のシールドを
  1つ手札に加える。その「S・トリガー」は使えない。その後、
  5−自分のシールド数の枚数だけ相手の手札を見ないで選び捨てさせる）
実挙動は full_rules で実カード自身を固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

TEXT = ("自分のシールドを１つ手札に加える。ただし、その"
        "「S・トリガー」は使えない。\n"
        "自分のシールドの数を５から引く。その枚数、相手の手札を"
        "見ないで選び、捨てさせる。")

_DIFF = {"sum": [5, {"mul": [-1, {"count": {"zone": "shield",
                                            "owner": "you"}}]}]}

FORM = {
    "id": "dmex17-087", "name": "イビルアイ・アドバンテージ",
    "types": ["spell"], "civs": ["darkness"], "cost": 6, "mana": 1,
    "spell": [
        {"op": "move",
         "select": {"zone": "shield", "owner": "you", "count": 1},
         "to": "hand", "reason": "break"},
        {"op": "discard",
         "select": {"zone": "hand", "owner": "opp", "count": _DIFF,
                    "chooser": "random"}}],
    "text": TEXT,
}


def test_evil_eye_registered_form():
    d = find(CONV, "dmex17-087")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert "aliases" not in d["source"]


def _cast_evil_eye(e):
    """実カードを唱え、相手の墓地が増えた最初の観測時点の状態を返す。
    観測は相手のターン開始ドローを含むため、相手の手札は
    ハンデス後の枚数＋1（ドロー）で照合する（主検証は墓地枚数）。"""
    played = False
    for _ in range(300):
        g1 = len(e.zlist("graveyard", 1))
        if played and g1 >= 1:
            return {"shield0": len(e.zlist("shield", 0)),
                    "hand0": len(e.zlist("hand", 0)),
                    "hand1": len(e.zlist("hand", 1)),
                    "grave1": g1}
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" \
                and "play:dmex17-087" in keys:
            e.answer([keys.index("play:dmex17-087")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("ハンデスが解決されなかった")


def test_evil_eye_five_shields_discards_one():
    """実カード: シールド5枚で 1枚を手札に加え、5-4=1枚ハンデス。"""
    e = setup(full_rules(),
              {"hand": ["dmex17-087"], "mana": ["T008"] * 6,
               "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    st = _cast_evil_eye(e)
    assert st == {"shield0": 4, "hand0": 1, "hand1": 4, "grave1": 1}


def test_evil_eye_two_shields_discards_four():
    """実カード: シールド2枚で 1枚を手札に加え、5-1=4枚ハンデス。"""
    e = setup(full_rules(),
              {"hand": ["dmex17-087"], "mana": ["T008"] * 6,
               "shield": ["T001"] * 2},
              {"hand": ["T001"] * 5, "shield": ["T001"] * 5})
    st = _cast_evil_eye(e)
    assert st == {"shield0": 1, "hand0": 1, "hand1": 2, "grave1": 4}
