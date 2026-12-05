"""語彙パイロット第584弾の実カード parse テスト（ラウンド618で登録）。

own_creature_highest_power_condition 家族:
- dm23ex3-049 聖域の終斗 ベルセルク: 各ターンの終わりに、
  すべてのクリーチャーの中で自分のクリーチャーのパワーが
  一番大きければ、自分のマナゾーンのカードを１枚、
  裏向きにしてもよい。攻撃制限の静的は partial の骨格の
  まま。
実挙動は踏み台の proto（T001 / T068）で固定する。
登録形の text は partial の原文がそのまま残った形
（改行は単一 \\n に正規化）。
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
    "id": "dm23ex3-049", "name": "聖域の終斗 ベルセルク",
    "types": ["creature"], "civs": ["nature"], "cost": 3,
    "power": 8000, "races": ["オラクル・セレス", "ガイア・コマンド"],
    "mana": 1, "keywords": ["guardman", "double_breaker"],
    "text": ("ガードマン（このクリーチャーをタップして、相手"
             "クリーチャーの攻撃先を、自分の他のクリーチャーから"
             "このクリーチャーに変更してもよい）\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "自分のマナゾーンに裏向きのカードが２枚以上"
             "なければ、このクリーチャーは攻撃できない。\n"
             "各ターンの終わりに、すべてのクリーチャーの中で"
             "自分のクリーチャーのパワーが一番大きければ、"
             "自分のマナゾーンのカードを１枚、裏向きにして"
             "もよい。（マナゾーンにある裏向きのカードは、"
             "マナの数字が１の無色カードとして扱う。その"
             "持ち主はそれをいつでも見てもよい）"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"not": {"cmp": [
             {"count": {"zone": "mana", "owner": "you",
                        "filter": {"face_down": True}}}, ">=", 2]}},
         "mod": {"deny": ["attack_creature", "attack_player"]}},
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"all": [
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
                  {"op": "flip_down",
                   "select": {"zone": "mana", "owner": "you",
                              "count": 1}}]}]}],
}


def test_049_registered_form():
    d = find(CONV, "dm23ex3-049")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_049_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm23ex3-049" not in ids, name


def _face_down_mana(e, p=0):
    return [c for c in e.zlist("mana", p)
            if e.s.cards[c].controller == p
            and e.s.cards[c].face_down]


def _run_until_opp_charge(rules, own_bz, foe_bz):
    e = setup(rules,
              {"bz": own_bz, "mana": ["T001"] * 4,
               "shield": ["T001"] * 5},
              {"bz": foe_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=10)
    prompts = 0
    first = True
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return e, prompts
        first = False
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_049_flips_at_own_turn_end():
    """実カード: 自分の 8000 が場の最大で単独なら、
    自分のターンの終わりにマナ１枚が裏向きになる。"""
    rules = full_rules()
    e, prompts = _run_until_opp_charge(rules, ["dm23ex3-049"],
                                       ["T068"])
    assert prompts == 1
    assert len(_face_down_mana(e)) == 1


def test_049_no_prompt_on_tie():
    """実カード対照: ２体いると 8000 同点で諮問は出ない。"""
    rules = full_rules()
    e, prompts = _run_until_opp_charge(
        rules, ["dm23ex3-049", "dm23ex3-049"], ["T068"])
    assert prompts == 0
    assert _face_down_mana(e) == []
