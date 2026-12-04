"""語彙パイロット第582弾の実カード parse テスト（ラウンド616で登録）。

largest_power_condition 家族:
- dmr08-018 ビッグ・パン・ダディ: 自分のターンのはじめに、
  バトルゾーンに他のどのクリーチャーよりもパワーが大きい
  自分のクリーチャーがあれば、山札の上から２枚を見て
  １枚を手札に、もう１枚をマナゾーンに置いてもよい。
  W・ブレイカー。
実挙動は踏み台の proto（T001 / T068 / T142）で固定する。
登録形の text は partial の原文（W・ブレイカーの注記は
半角括弧・「２枚」）がそのまま残った形。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_MAX_YOU = {"max_power": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}}}

FORM = {
    "id": "dmr08-018", "name": "ビッグ・パン・ダディ",
    "types": ["creature"], "civs": ["nature"], "cost": 7,
    "power": 7000, "races": ["ドリームメイト"], "mana": 1,
    "keywords": ["double_breaker"],
    "text": ("自分のターンのはじめに、バトルゾーンに他の"
             "どのクリーチャーよりもパワーが大きい自分の"
             "クリーチャーがあれば、自分の山札の上から"
             "２枚を見て、そのうちの１枚を自分の手札に"
             "加え、もう１枚をマナゾーンに置いてもよい。\n"
             "W・ブレイカー(このクリーチャーはシールドを"
             "２枚ブレイクする)"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_start"},
         "if": {"all": [
             {"is_turn": "you"},
             {"cmp": [_MAX_YOU, ">",
                      {"max_power": {"zone": "bz", "owner": "opp",
                                     "filter": {"types": ["creature"]}}}]},
             {"cmp": [{"count": {"zone": "bz", "owner": "any",
                                 "filter": {"types": ["creature"],
                                            "power_ge": _MAX_YOU}}},
                      "==", 1]}]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"zone": "deck", "owner": "you",
                              "from_top": 2, "look": True,
                              "count": "all"},
                   "as": "a"},
                  {"op": "move",
                   "select": {"ref": "a", "count": 1},
                   "to": "hand", "reason": "draw"},
                  {"op": "move",
                   "select": {"ref": "a", "count": "all"},
                   "to": "mana", "reason": "put"}]}]}],
}


def test_018_registered_form():
    d = find(CONV, "dmr08-018")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _run(rules, own_bz, foe_bz):
    e = setup(rules,
              {"bz": own_bz, "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"bz": foe_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=6)
    offered = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0:
            return e, offered
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            offered = True
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の charge に到達しなかった")


def test_018_fires_when_own_creature_is_largest():
    """実カード: 自分の 7000 が場の最大で同点もなければ、
    ターンのはじめに山札の上２枚が手札１・マナ１に
    分かれる。"""
    rules = full_rules()
    e, offered = _run(rules, ["dmr08-018", "T001"], ["T068"])
    assert offered
    assert _defns(e, "hand", 0).count("T001") == 1
    assert len(e.zlist("mana", 0)) == 4
    assert len(e.zlist("deck", 0)) == 4
    assert sorted(_defns(e, "bz", 0)) == ["T001", "dmr08-018"]


def test_018_no_fire_when_opponent_is_larger():
    """実カード対照: 相手に 13000 がいれば提示されない。"""
    rules = full_rules()
    e, offered = _run(rules, ["dmr08-018"], ["T142"])
    assert not offered
    assert _defns(e, "hand", 0).count("T001") == 1
    assert len(e.zlist("mana", 0)) == 3
    assert len(e.zlist("deck", 0)) == 5
