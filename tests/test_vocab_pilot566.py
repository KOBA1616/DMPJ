"""語彙パイロット第566弾: arithmetic_count（差し引きの枚数計算、pure 1件）。

新規語彙は足さない: 「自分のシールドの数を5から引く。その枚数」は
第559・598弾で確立した差分式 {sum: [5, {mul: [-1, {count: shield}]}]}
を discard の count に使う形で表せる。残っていた dmex17-087
イビルアイ・アドバンテージの残り条項も既存形で足りる:
- 「自分のシールドを1つ手札に加える。ただし、その『S・トリガー』は
  使えない」は move {zone: shield → hand, reason: break}
  （dm24ex3-tf26 コダマダンス・チャージャーの同文面の登録形。
  S・トリガーの宣言はブレイクの流れでしか起きないため自動的に
  満たされる）。
- 「相手の手札を見ないで選び、捨てさせる」は discard
  {chooser: random} の確立形。
式は実行時に評価されるため、先にシールドを手札に加えた後の
シールド数で引く原文の順序がそのまま再現される。
- T1483 イビルアイ型: dmex17-087 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1483 = ("自分のシールドを１つ手札に加える。ただし、その"
             "「S・トリガー」は使えない。\n"
             "自分のシールドの数を５から引く。その枚数、相手の"
             "手札を見ないで選び、捨てさせる。")

_DIFF = {"sum": [5, {"mul": [-1, {"count": {"zone": "shield",
                                            "owner": "you"}}]}]}

FORM_1483 = {
    "id": "T1483", "name": "T1483 イビルアイ型",
    "types": ["spell"], "civs": ["darkness"], "cost": 6, "mana": 1,
    "spell": [
        {"op": "move",
         "select": {"zone": "shield", "owner": "you", "count": 1},
         "to": "hand", "reason": "break"},
        {"op": "discard",
         "select": {"zone": "hand", "owner": "opp", "count": _DIFF,
                    "chooser": "random"}}],
    "text": TEXT_1483,
}


def test_pilot566_parse_and_skeleton():
    d = find(PROTO, "T1483")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1483
    parse_card(d, TABLES)


def _cast_1483(e):
    """T1483 を唱え、相手の墓地が増えた最初の観測時点の状態を返す。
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
        if not played and d["kind"] == "main" and "play:T1483" in keys:
            e.answer([keys.index("play:T1483")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("ハンデスが解決されなかった")


def test_pilot566_five_shields_discards_one(rules):
    """シールド5枚: 1枚を手札に加え（残り4枚）、5-4=1枚ハンデス。"""
    e = setup(rules,
              {"hand": ["T1483"], "mana": ["T008"] * 6,
               "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    st = _cast_1483(e)
    assert st == {"shield0": 4, "hand0": 1, "hand1": 4, "grave1": 1}   # hand1 は 4-1+1（ドロー）


def test_pilot566_two_shields_discards_four(rules):
    """シールド2枚: 1枚を手札に加え（残り1枚）、5-1=4枚ハンデス。"""
    e = setup(rules,
              {"hand": ["T1483"], "mana": ["T008"] * 6,
               "shield": ["T001"] * 2},
              {"hand": ["T001"] * 5, "shield": ["T001"] * 5})
    st = _cast_1483(e)
    assert st == {"shield0": 1, "hand0": 1, "hand1": 2, "grave1": 4}   # hand1 は 5-4+1（ドロー）


def test_pilot566_zero_shields_discards_five(rules):
    """シールド0枚: 加えるものはなく、5-0=5枚ハンデス。"""
    e = setup(rules,
              {"hand": ["T1483"], "mana": ["T008"] * 6, "shield": []},
              {"hand": ["T001"] * 6, "shield": ["T001"] * 5})
    st = _cast_1483(e)
    assert st == {"shield0": 0, "hand0": 0, "hand1": 2, "grave1": 5}   # hand1 は 6-5+1（ドロー）
