"""語彙パイロット第580弾: graveyard_summon_permission
（バトルゾーンに自分のフィールドがあれば、この
クリーチャーを自分の墓地から召喚してもよい、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 墓地からの自己召喚許可は static {zone: graveyard,
  affects: self, mod: {allow: [summon_from_graveyard]}}
  （dm26sd1-y005 の登録形）。
- 条件「バトルゾーンに自分のフィールドがあれば」は
  static の if {exists: {zone: bz, owner: you,
  filter: {types: [field]}}}（exists の selector 形は
  登録先例あり。フィールドは types: [field] で D2
  フィールド／ドラゴニック・フィールドを併せて指す）。
- スピードアタッカーは keyword speed_attacker。
- 「マナゾーンに置く時、このカードはタップして置く」は
  多色カードのルール（405.1。エンジン core が civs
  2つ以上をマナに置く時にタップさせる）で、変換済み
  カード（dm10-037 等）では一貫して text のみで表す。
- T1500 ドルハカバ型: promoy15-078 と同形。
踏み台: T193（D2フィールド役）/ T1497（闇マナ役）/
T1090（火マナ役）/ T001（盾役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1500 = ("マナゾーンに置く時、このカードはタップして置く。"
             "スピードアタッカー（このクリーチャーは召喚酔いしない）"
             "バトルゾーンに自分のフィールドがあれば、"
             "このクリーチャーを自分の墓地から召喚してもよい。")

FORM_1500 = {
    "id": "T1500", "name": "T1500 ドルハカバ型",
    "types": ["creature"], "civs": ["darkness", "fire"],
    "cost": 5, "power": 3000,
    "races": ["ソニックコマンド", "イニシャルズX"], "mana": 1,
    "keywords": ["speed_attacker"],
    "text": TEXT_1500,
    "abilities": [
        {"kind": "static", "zone": "graveyard",
         "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "you",
                           "filter": {"types": ["field"]}}},
         "mod": {"allow": ["summon_from_graveyard"]}}],
}

MANA = ["T1497"] * 3 + ["T1090"] * 2   # 闇3＋火2＝5マナ


def test_pilot580_parse_and_skeleton():
    d = find(PROTO, "T1500")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1500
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


def test_pilot580_grave_summon_with_field(rules):
    """自分のフィールドがあれば、墓地から召喚できる。
    スピードアタッカーなので出たターンに攻撃できる。"""
    e = setup(rules,
              {"graveyard": ["T1500"], "bz": ["T193"],
               "mana": MANA, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    seen = {}

    def stop(e, d):
        if d["kind"] == "attack":
            keys = [o["key"] for o in d["options"]]
            if any(k.startswith("attack:T1500") for k in keys):
                seen["keys"] = keys
                return True
        return False

    _drive(e, stop, play_key="play:T1500:rush")
    assert _defns(e, "bz", 0) == ["T193", "T1500"]
    assert _defns(e, "graveyard", 0) == []
    assert "attack:T1500:player" in seen["keys"]


def test_pilot580_no_summon_without_field(rules):
    """対照: フィールドがなければ墓地召喚は提示されず、
    T1500 は墓地に残る。"""
    e = setup(rules,
              {"graveyard": ["T1500"], "mana": MANA,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    seen = {"offered": False}

    def watch(e, d):
        keys = [o["key"] for o in d["options"]]
        if any(k.startswith("play:T1500") for k in keys):
            seen["offered"] = True
        return d["kind"] == "charge" and d["player"] == 1

    _drive(e, watch, play_key="play:T1500:rush")
    assert not seen["offered"]
    assert _defns(e, "graveyard", 0) == ["T1500"]
    assert _defns(e, "bz", 0) == []
