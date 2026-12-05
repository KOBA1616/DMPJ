# -*- coding: utf-8 -*-
"""第675弾の実カードテスト: dmrp16-062《夜に吹くシト》（shield_swap）。

実カードでプロト T1609 と同じ挙動（CIP で自分のシールド1枚と山札の上1枚を
入れ替える）になることを確かめる。同名別刷りなし。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_062 = {
    "id": "dmrp16-062", "name": "夜に吹くシト",
    "types": ["creature"], "civs": ["light"],
    "cost": 2, "power": 1000, "mana": 1,
    "races": ["イニシエート", "月光王国"],
    "text": ("このクリーチャーがバトルゾーンに出た時、自分のシールドカードを１枚見る。"
             "そのカードと、自分の山札の上から１枚目を入れ替えてもよい。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "choose",
              "select": {"zone": "shield", "owner": "you", "count": 1,
                         "look": True},
              "as": "s"},
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 1,
                         "look": True},
              "as": "d"},
             {"op": "move", "select": {"ref": "s"}, "to": "deck",
              "reason": "put", "position": "top"},
             {"op": "move", "select": {"ref": "d"}, "to": "shield",
              "reason": "charge"},
         ]}]},
    ],
    "source": {"official": "dmrp16-062", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _answer_default(e, d, may_yes=True, pick_shield="T002"):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] in ("yes_no", "may"):
        if not may_yes and keys == ["yes", "no"]:
            e.answer([keys.index("no")])
        else:
            e.answer([keys.index("yes") if "yes" in keys else 0])
    elif d["kind"] == "choose_cards" and any(k.startswith("shield:") for k in keys):
        idx = next(i for i, k in enumerate(keys) if pick_shield in k)
        e.answer([idx])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def drive(e, stop_at_play=None, max_steps=400, may_yes=True, pick_shield="T002"):
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done"
        keys = [o["key"] for o in d["options"]]
        if stop_at_play and d["kind"] == "main" and stop_at_play in keys:
            e.answer([keys.index(stop_at_play)])
            return "played"
        _answer_default(e, d, may_yes, pick_shield)
    raise AssertionError("drive did not settle")


def drive_until(e, pred, max_steps=100, may_yes=True, pick_shield="T002"):
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        if pred(d):
            return d
        _answer_default(e, d, may_yes, pick_shield)
    raise AssertionError("condition never met")


def _spec():
    return {"hand": ["dmrp16-062"], "mana": ["T004", "T004"],
            "shield": ["T002", "T004", "T005", "T007", "T008"]}


def test_pilot675_cards_parse():
    assert parse_card(FORM_062, TABLES) is not None


def test_pilot675_cards_swap(rules):
    """実カード: シールド1枚と山札の上1枚が入れ替わる。"""
    e = setup(rules, _spec(), {})
    shields = list(e.zlist("shield", 0))
    deck_top = e.zlist("deck", 0)[0]
    picked = next(c for c in shields if e.s.cards[c].defn == "T002")
    assert drive(e, "play:dmrp16-062") == "played"
    drive_until(e, lambda d: d["player"] == 1)
    assert e.zlist("deck", 0)[0] == picked
    assert e.s.cards[picked].zone == "deck"
    assert e.s.cards[deck_top].zone == "shield"
    assert deck_top in e.zlist("shield", 0)
    assert len(e.zlist("shield", 0)) == 5


def test_pilot675_cards_may_decline(rules):
    """実カード: may を辞退すれば何も変わらない。"""
    e = setup(rules, _spec(), {})
    shields = list(e.zlist("shield", 0))
    deck_top = e.zlist("deck", 0)[0]
    assert drive(e, "play:dmrp16-062", may_yes=False) == "played"
    drive_until(e, lambda d: d["player"] == 1, may_yes=False)
    assert list(e.zlist("shield", 0)) == shields
    assert e.zlist("deck", 0)[0] == deck_top
