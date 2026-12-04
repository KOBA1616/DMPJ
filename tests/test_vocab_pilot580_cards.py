"""語彙パイロット第580弾の実カード parse テスト（ラウンド614で登録）。

graveyard_summon_permission 家族:
- promoy15-078 終断デルタ ドルハカバ: バトルゾーンに自分の
  フィールドがあれば、自分の墓地から召喚してもよい。
  スピードアタッカー。
実挙動は踏み台の proto（T193 / T1497 / T1090 / T001）で
固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM = {
    "id": "promoy15-078", "name": "終断デルタ ドルハカバ",
    "types": ["creature"], "civs": ["darkness", "fire"],
    "cost": 5, "power": 3000,
    "races": ["ソニックコマンド", "イニシャルズX"], "mana": 1,
    "keywords": ["speed_attacker"],
    "text": ("マナゾーンに置く時、このカードはタップして置く。"
             "スピードアタッカー（このクリーチャーは召喚酔いしない）"
             "バトルゾーンに自分のフィールドがあれば、"
             "このクリーチャーを自分の墓地から召喚してもよい。"),
    "abilities": [
        {"kind": "static", "zone": "graveyard",
         "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "you",
                           "filter": {"types": ["field"]}}},
         "mod": {"allow": ["summon_from_graveyard"]}}],
}

MANA = ["T1497"] * 3 + ["T1090"] * 2   # 闇3＋火2＝5マナ


def test_078_registered_form():
    d = find(CONV, "promoy15-078")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, stop, play_key=None):
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if stop(e, d):
            return d
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "charge":
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            hit = next((k for k in keys if k == play_key), None)
            e.answer([keys.index(hit)] if hit
                     else [keys.index("pass")])
        elif d["kind"] == "attack":
            e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止条件に到達しなかった")


def test_078_grave_summon_with_field():
    """実カード: 自分のフィールドがあれば墓地から召喚でき、
    出たターンに攻撃できる。"""
    rules = full_rules()
    e = setup(rules,
              {"graveyard": ["promoy15-078"], "bz": ["T193"],
               "mana": MANA, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    seen = {}

    def stop(e, d):
        if d["kind"] == "attack":
            keys = [o["key"] for o in d["options"]]
            if any(k.startswith("attack:promoy15-078")
                   for k in keys):
                seen["keys"] = keys
                return True
        return False

    _drive(e, stop, play_key="play:promoy15-078:rush")
    assert _defns(e, "bz", 0) == ["T193", "promoy15-078"]
    assert _defns(e, "graveyard", 0) == []
    assert "attack:promoy15-078:player" in seen["keys"]


def test_078_no_summon_without_field():
    """実カード対照: フィールドがなければ墓地召喚は
    提示されない。"""
    rules = full_rules()
    e = setup(rules,
              {"graveyard": ["promoy15-078"], "mana": MANA,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    seen = {"offered": False}

    def watch(e, d):
        keys = [o["key"] for o in d["options"]]
        if any(k.startswith("play:promoy15-078") for k in keys):
            seen["offered"] = True
        return d["kind"] == "charge" and d["player"] == 1

    _drive(e, watch, play_key="play:promoy15-078:rush")
    assert not seen["offered"]
    assert _defns(e, "graveyard", 0) == ["promoy15-078"]
