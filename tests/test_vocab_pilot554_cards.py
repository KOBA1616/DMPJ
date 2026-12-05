"""語彙パイロット第554弾の実カード parse テスト（ラウンド588で登録）。

turn_attack_count 家族:
- dm25rp3-020 《黒魔誕ダーク・ジオス》: G・ストライク＋マッハファイター
  （partial の確立形）＋「自分のクリーチャーが攻撃する時、そのターン
  ２度目の攻撃で自分の同名がなければ、マナゾーンから出してもよい」
  （zone: mana 誘発＋ turn_count {kind: attack} == 2 ＋ name 数え == 0
  ＋ may move reason: put）。
実挙動は proto の攻撃役（T005/T007）で固定する。
"""
import os
from collections import Counter
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_020 = {
    "id": "dm25rp3-020",
    "name": "黒魔誕ダーク・ジオス",
    "types": ["creature"], "civs": ["nature"], "cost": 5, "power": 5000,
    "races": ["デーモン・コマンド"], "mana": 1, "keywords": ["g_strike"],
    "text": ("{GS} G・ストライク（このカードを自分のシールドゾーンから"
             "手札に加える時、表向きにし、相手のクリーチャーを１体選んでもよい。"
             "このターン、そのクリーチャーは攻撃できない）\n"
             "マッハファイター（このクリーチャーは、出たターンの間、"
             "タップまたはアンタップしているクリーチャーを攻撃できる）\n"
             "自分のクリーチャーが攻撃する時、そのターン２度目の"
             "クリーチャーの攻撃で、自分の《黒魔誕ダーク・ジオス》が"
             "なければ、このクリーチャーを自分のマナゾーンから出してもよい。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                 "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "trigger", "zone": "mana",
         "when": {"event": "attack", "subject": {"owner": "you"}},
         "if": {"all": [
             {"cmp": [{"turn_count": {"kind": "attack", "owner": "you"}},
                      "==", 2]},
             {"cmp": [{"count": {"zone": "bz", "owner": "you",
                                 "filter": {"name": "黒魔誕ダーク・ジオス"}}},
                      "==", 0]}]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move", "select": {"ref": "self"},
                   "to": "bz", "reason": "put"}]}]}],
}


def test_020_parse_and_skeleton():
    d = find(CONV, "dm25rp3-020")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_020
    parse_card(d, TABLES)


def test_020_real_card_second_attack_puts_from_mana():
    """実カード: マナゾーンにある実カードが、2度目の攻撃の時に
    may で提示され、了承すると場に出る。"""
    e = scenario.build(full_rules(), {
        "p0": {"bz": ["T005", "T007"], "mana": ["dm25rp3-020", "T001"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": 590})
    want = ["attack:T005:player", "attack:T007:player"]
    may_log = []
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack":
            nxt = next((k for k in want if k in keys), None)
            if nxt is not None:
                e.answer([keys.index(nxt)])
                want.remove(nxt)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            may_log.append(d)
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert len(may_log) == 1
    defns = Counter(e.s.cards[c].defn for c in e.zlist("bz", 0))
    assert defns.get("dm25rp3-020", 0) == 1
    defns_m = Counter(e.s.cards[c].defn for c in e.zlist("mana", 0))
    assert defns_m.get("dm25rp3-020", 0) == 0
