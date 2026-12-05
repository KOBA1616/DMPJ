"""語彙パイロット第592弾の実カード parse テスト（ラウンド626で登録）。

cost_comparison_with_variable 家族:
- dm24ex3-029 ケンスケのツールボックス: CIP で
  自分のシールドを１つ手札に加える（move
  reason: break）。アンタップした時、手札を１枚
  捨ててもよい。そうしたら、その捨てた手札より
  コストが小さい相手のクリーチャーを１体選び
  破壊する（may [discard as: d, if exists {ref: d}
  then destroy {filter: cost_le {sum: [{cost_of: d},
  -1]}}]）。
実挙動は踏み台の proto（T1442 / T068 / T001 /
T112）で固定する。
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
    "id": "dm24ex3-029", "name": "ケンスケのツールボックス",
    "types": ["creature"], "civs": ["fire"], "cost": 2,
    "power": 3000, "races": ["ゼノパーツ"], "mana": 1,
    "text": ("このクリーチャーが出た時、自分のシールドを"
             "１つ手札に加える。ただし、その「S・トリガー」は"
             "使えない。\n"
             "このクリーチャーがアンタップした時、自分の手札を"
             "１枚捨ててもよい。そうしたら、その捨てた手札より"
             "コストが小さい相手のクリーチャーを１体選び、"
             "破壊する。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "shield", "owner": "you",
                         "count": 1},
              "to": "hand", "reason": "break"}]},
        {"kind": "trigger",
         "when": {"event": "untap", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "discard",
                   "select": {"zone": "hand", "owner": "you",
                              "count": 1},
                   "as": "d"},
                  {"op": "if",
                   "cond": {"exists": {"ref": "d"}},
                   "then": [
                       {"op": "destroy",
                        "select": {
                            "zone": "bz", "owner": "opp",
                            "filter": {
                                "types": ["creature"],
                                "cost_le": {"sum": [
                                    {"cost_of": "d"}, -1]}},
                            "count": 1}}]}]}]}],
}


def test_029_registered_form():
    d = find(CONV, "dm24ex3-029")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_029_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm24ex3-029" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_029_cip_shield_to_hand():
    """実カード: 召喚すると CIP でシールドが手札に
    加わる（シールド５→４）。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm24ex3-029"], "mana": ["T1442", "T1442"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:dm24ex3-029" in keys:
            e.answer([keys.index("play:dm24ex3-029")])
            played = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert len(e.zlist("shield", 0)) == 4
    assert _defns(e, "hand", 0) == ["T001"]
    assert _defns(e, "bz", 0) == ["dm24ex3-029"]


def test_029_untap_discard_and_destroy_smaller():
    """実カード: 攻撃してタップ→次のターンのはじめに
    アンタップ誘発。コスト3の T068 を捨てると、それ
    より小さい相手の T001 だけが破壊できる。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm24ex3-029"], "hand": ["T068"],
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T068"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    own_charges = 0
    offered = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0:
            own_charges += 1
            if own_charges == 2:
                break
            e.answer([next(i for i, o in enumerate(d["options"])
                           if o["key"] == "pass")])
            continue
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and "attack:dm24ex3-029:player" in keys:
            e.answer([keys.index("attack:dm24ex3-029:player")])
            attacked = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            offered = True
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif d["kind"] == "choose_cards":
            hand_opts = [i for i, o in enumerate(d["options"])
                         if o.get("cid") is not None
                         and e.s.cards[o["cid"]].zone == "hand"
                         and e.s.cards[o["cid"]].controller == 0]
            foe_opts = [i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].zone == "bz"
                        and e.s.cards[o["cid"]].controller == 1]
            if hand_opts:
                pick = next(i for i in hand_opts
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == "T068")
                e.answer([pick])
            elif foe_opts:
                e.answer([foe_opts[0]])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert attacked and offered
    assert _defns(e, "bz", 1) == ["T068"]
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "graveyard", 0) == ["T068"]
    assert _defns(e, "hand", 0) == ["T001"]
