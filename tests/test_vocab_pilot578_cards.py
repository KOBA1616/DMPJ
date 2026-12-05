"""語彙パイロット第578弾の実カード parse テスト（ラウンド612で登録）。

trigger_when_drawn 家族:
- dm22rp2x-tr4 知識の破壊者デストルツィオーネ: このカードを
  引いた時、このカード以外に手札が１枚もなければ、表向きに
  してもよい。そうしたら、相手のクリーチャーを１体破壊する。
  出た時、相手は自身の手札をすべて捨てる。T・ブレイカー。
実挙動は踏み台の proto（T001 / T1497）で固定する。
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
    "id": "dm22rp2x-tr4", "name": "知識の破壊者デストルツィオーネ",
    "types": ["creature"], "civs": ["darkness"], "cost": 10,
    "power": 17000, "races": ["デーモン・コマンド"], "mana": 1,
    "keywords": ["triple_breaker"],
    "text": ("このカードを引いた時、このカード以外に自分の"
             "手札が１枚もなければ、表向きにしてもよい。"
             "そうしたら、相手のクリーチャーを１体破壊する。\n"
             "このクリーチャーが出た時、相手は自身の手札を"
             "すべて捨てる。\n"
             "T・ブレイカー"),
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "draw", "subject": "self"},
         "if": {"cmp": [{"count": {"zone": "hand",
                                   "owner": "you"}}, "==", 1]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"ref": "self"},
                   "as": "shown", "reveal": True},
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"]},
                              "count": 1}}]}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp",
                         "count": "all"},
              "as": "h"},
             {"op": "move",
              "select": {"ref": "h", "count": "all"},
              "to": "graveyard", "reason": "discard"}]}],
}


def test_tr4_registered_form():
    d = find(CONV, "dm22rp2x-tr4")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, stop):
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
            hit = next((k for k in keys
                        if k == "play:dm22rp2x-tr4"), None)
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


def test_tr4_drawn_trigger_destroys():
    """実カード: 山札がすべて実カード（filler）で、手札0枚から
    ターン2のドローで引くと誘発し、相手のクリーチャーを
    破壊する。"""
    rules = full_rules()
    e = setup(rules,
              {"shield": ["T001"] * 5},
              {"bz": ["T001"], "hand": ["T001"],
               "shield": ["T001"] * 5},
              filler="dm22rp2x-tr4")
    seen = {"p1charge": False}

    def stop(e, d):
        if d["kind"] == "charge" and d["player"] == 1:
            seen["p1charge"] = True
        return (seen["p1charge"] and d["kind"] == "charge"
                and d["player"] == 0)

    _drive(e, stop)
    assert _defns(e, "hand", 0) == ["dm22rp2x-tr4"]
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "graveyard", 1) == ["T001"]


def test_tr4_cip_discards_opponent_hand():
    """実カード CIP: 召喚すると相手は手札をすべて捨てる。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm22rp2x-tr4"],
               "mana": ["T1497"] + ["T001"] * 9,
               "shield": ["T001"] * 5},
              {"hand": ["T001", "T001"], "shield": ["T001"] * 5})

    def stop(e, d):
        return d["kind"] == "charge" and d["player"] == 1

    _drive(e, stop)
    assert _defns(e, "bz", 0) == ["dm22rp2x-tr4"]
    assert _defns(e, "hand", 1) == ["T001"]
    assert _defns(e, "graveyard", 1) == ["T001", "T001"]
