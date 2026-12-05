"""語彙パイロット第565弾の実カード parse テスト（ラウンド599で登録）。

shield_count_tiers 家族1件:
- dm32-079 アストラル・ラッシュ（進化: サイバー種族の上に置く。
  出た時、自分のシールドが0枚なら3枚、1枚なら2枚、2枚なら1枚引き、
  その後クリーチャーを1体手札に戻してもよい）
原文は「出した時」で「召喚によって」ではないため、誘発の when に
reason: summon は付けない（submit の lint 助言もこの読みで不採用）。
実挙動は full_rules で実カード自身を固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

TEXT = ("進化-自分の「サイバー」と種族にあるクリーチャー１体の上に置く。\n"
        "このクリーチャーをバトルゾーンに出した時、自分のシールドが"
        "１枚もなければカードを３枚引き、１枚だけあれば２枚引き、"
        "２枚ちょうどあれば１枚引く。その後、バトルゾーンの"
        "クリーチャーを１体選び、持ち主の手札に戻してもよい。")

_SHIELD_COUNT = {"count": {"zone": "shield", "owner": "you"}}


def _tier(n, draw):
    return {"op": "if",
            "cond": {"cmp": [dict(_SHIELD_COUNT), "==", n]},
            "then": [{"op": "draw", "count": draw}]}


FORM = {
    "id": "dm32-079", "name": "アストラル・ラッシュ",
    "types": ["creature", "evolution"], "civs": ["water"], "cost": 4,
    "power": 5000, "races": ["サイバー・ウイルス"], "mana": 1,
    "evolve_from": {"race_has": "サイバー"},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             _tier(0, 3), _tier(1, 2), _tier(2, 1),
             {"op": "may",
              "body": [{"op": "bounce",
                        "select": {"zone": "bz", "owner": "any",
                                   "filter": {"types": ["creature"]},
                                   "count": 1}}]}]}],
    "text": TEXT,
}


def test_astral_registered_form():
    d = find(CONV, "dm32-079")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dm32-079hc"]


def _play_astral(e):
    """実カードを進化で出し、CIP の may で断る。戻り値: may 時点の手札数。"""
    played = False
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" \
                and "play:dm32-079" in keys:
            e.answer([keys.index("play:dm32-079")])
            played = True
        elif d["kind"] == "yes_no":
            hand_at_may = len(e.zlist("hand", 0))
            e.answer([keys.index("no")])
            return hand_at_may
        elif d["kind"] in ("choose_evo_source", "pay_mana"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("CIP の may に到達しなかった")


def test_astral_zero_shields_draws_three():
    """実カード: シールド0枚で出ると3枚引く。"""
    e = setup(full_rules(),
              {"bz": ["T1482"], "hand": ["dm32-079"],
               "mana": ["T1482"] * 4, "shield": []},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    assert _play_astral(e) == 3
    assert len(e.zlist("deck", 0)) == 17


def test_astral_two_shields_draws_one():
    """実カード: シールド2枚ちょうどで出ると1枚引く。"""
    e = setup(full_rules(),
              {"bz": ["T1482"], "hand": ["dm32-079"],
               "mana": ["T1482"] * 4, "shield": ["T001"] * 2},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    assert _play_astral(e) == 1
    assert len(e.zlist("deck", 0)) == 19
