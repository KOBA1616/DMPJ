"""語彙パイロット第573弾の実カード parse テスト（ラウンド607で登録）。

destroyed_this_turn_condition 家族:
- dm26ex2-mc012 「ちくしょおおおおおおっー!!」: 相手のターンの
  終わりに、そのターン自分のクリーチャーが破壊されていて、
  自分のマナゾーンに闇と火文明があれば、手札からコストを
  支払わずに唱えてもよい。相手のクリーチャーを1体破壊し、
  任意で自分の手札をすべて捨てて3枚引く。
実挙動は踏み台の proto（T001 / T142 / T1445 / T1442）で固定する。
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
    "id": "dm26ex2-mc012", "name": "「ちくしょおおおおおおっー!!」",
    "types": ["spell"], "civs": ["darkness", "fire"], "cost": 6,
    "mana": 1,
    "text": ("相手のターンの終わりに、そのターン自分のクリーチャーが"
             "破壊されていて、自分のマナゾーンに闇と火文明があれば、"
             "この呪文をコストを支払わずに唱えてもよい。\n"
             "相手のクリーチャーを１体選び、破壊する。\n"
             "自分の手札をすべて捨ててもよい。そうしたら、"
             "カードを３枚引く。"),
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "turn_end", "player": "opp"},
         "if": {"all": [
             {"cmp": [{"turn_count": {"kind": "destroyed",
                                       "owner": "you"}}, ">=", 1]},
             {"exists": {"zone": "mana", "owner": "you",
                         "filter": {"civs": ["darkness"]}}},
             {"exists": {"zone": "mana", "owner": "you",
                         "filter": {"civs": ["fire"]}}}]},
         "effect": [
             {"op": "may",
              "body": [{"op": "play_free",
                        "select": {"ref": "self", "count": 1}}]}]}],
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "may",
         "body": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "count": "all"},
              "as": "d"},
             {"op": "move",
              "select": {"ref": "d", "count": "all"},
              "to": "graveyard", "reason": "discard"},
             {"op": "draw", "count": 3}]}],
}


def test_mc012_registered_form():
    d = find(CONV, "dm26ex2-mc012")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, foe_attacks):
    attacked = False
    foe_attacked = False
    cast_answered = False
    discard_answered = False
    own_charges = 0
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 0:
            own_charges += 1
            if own_charges >= 2:
                return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked and "attack:T001:player" in keys:
            e.answer([keys.index("attack:T001:player")])
            attacked = True
        elif d["kind"] == "attack" and d["player"] == 1 \
                and foe_attacks and not foe_attacked \
                and "attack:T142:T001" in keys:
            e.answer([keys.index("attack:T142:T001")])
            foe_attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no" and d["player"] == 0 \
                and foe_attacked and not cast_answered:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
            cast_answered = True
        elif d["kind"] == "yes_no" and d["player"] == 0 \
                and cast_answered and not discard_answered:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
            discard_answered = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の charge に到達しなかった")


def test_mc012_cast_at_opp_turn_end():
    """実カード: 相手ターンに自分のクリーチャーが破壊されると、
    相手ターン終わりに手札から無料で唱えられる。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm26ex2-mc012", "T001", "T001"],
               "bz": ["T001"],
               "mana": ["T1445", "T1442", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T142"], "shield": ["T001"] * 5})
    _drive(e, foe_attacks=True)
    assert _defns(e, "graveyard", 1) == ["T142"]
    assert sorted(_defns(e, "graveyard", 0)) == \
        ["T001", "T001", "T001", "dm26ex2-mc012"]
    assert "dm26ex2-mc012" not in _defns(e, "hand", 0)


def test_mc012_no_cast_without_destruction():
    """実カード: 破壊が無ければ提示されず手札に残る。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm26ex2-mc012", "T001", "T001"],
               "bz": ["T001"],
               "mana": ["T1445", "T1442", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T142"], "shield": ["T001"] * 5})
    _drive(e, foe_attacks=False)
    assert "dm26ex2-mc012" in _defns(e, "hand", 0)
    assert _defns(e, "graveyard", 1) == []
