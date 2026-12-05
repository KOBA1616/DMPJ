"""語彙パイロット第553弾の実カード parse テスト（ラウンド587で登録）。

count_cards_drawn_this_turn 家族:
- dm12-010 《ギガブランド》: 「相手プレイヤーは、カードを２枚以上引いた
  ターンの終わりに、自分自身の手札をすべて捨てる。」
  誘発 when {event: turn_end}＋ if {cmp: [{drew: {owner: opp}}, ">=", 2]}、
  全捨ては choose count: all → move reason: discard（確立形）。
実挙動は proto の役（T1462 自分ドロー呪文）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_010 = {
    "id": "dm12-010",
    "name": "ギガブランド",
    "types": ["creature"], "civs": ["darkness"], "cost": 6, "power": 3000,
    "races": ["キマイラ"], "mana": 1,
    "text": "相手プレイヤーは、カードを２枚以上引いたターンの終わりに、自分自身の手札をすべて捨てる。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"cmp": [{"drew": {"owner": "opp"}}, ">=", 2]},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp", "count": "all"},
              "as": "d"},
             {"op": "move",
              "select": {"ref": "d", "count": "all"},
              "to": "graveyard", "reason": "discard"}]}],
}


def test_010_parse_and_skeleton():
    d = find(CONV, "dm12-010")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_010
    parse_card(d, TABLES)


def test_010_real_card_opponent_discards_all():
    """実カード: 相手が自分のターンにターン引き＋呪文で計3枚引くと、
    そのターンの終わりに相手は手札をすべて捨てる。"""
    e = scenario.build(full_rules(), {
        "p0": {"bz": ["dm12-010"], "deck": ["T001"] * 20,
               "shield": ["T001"]},
        "p1": {"hand": ["T1462", "T001", "T001"],
               "mana": ["T003"] * 3,
               "deck": ["T001"] * 20, "shield": ["T001"] * 5},
        "seed": 587})
    plays = {"play:T1462"}
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if (d["kind"] == "charge" and d["player"] == 0
                and e.s.turn >= 3):
            break
        keys = [o["key"] for o in d["options"]]
        hit = next((k for k in plays if k in keys), None)
        if d["kind"] == "main" and hit is not None:
            e.answer([keys.index(hit)])
            plays.discard(hit)
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert len(e.zlist("hand", 1)) == 0
    assert len(e.zlist("graveyard", 1)) == 6
