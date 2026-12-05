# -*- coding: utf-8 -*-
"""第681弾の実カード側: dmx20-010《奇天烈 サイコロン》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（引く2枚と
底へ行く2枚）。同名別刷りなし。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dmx20-010", "name": "奇天烈 サイコロン",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 4000, "mana": 1,
    "races": ["マジック・コマンド", "侵略者"],
    "text": ("このクリーチャーがバトルゾーンに出た時、カードを２枚引く。"
             "その後、自分の手札を相手に２枚見ないで選ばせ、"
             "好きな順序で山札の一番下に置く。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "draw", "count": 2},
                    {"op": "choose",
                     "select": {"zone": "hand", "owner": "you",
                                "chooser": "random", "count": 2},
                     "as": "c"},
                    {"op": "move",
                     "select": {"ref": "c", "count": "all"},
                     "to": "deck", "position": "bottom",
                     "reason": "put", "order": "choose"}]},
    ],
    "source": {"official": "dmx20-010", "review": "pending"},
}


def _drive(e, stop, summons=None, limit=800):
    summons = list(summons or [])
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and summons:
            want = f"play:{summons[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                summons.pop(0)
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def test_pilot681_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot681_cards_draw_then_bottom_two():
    rules = full_rules()
    e = setup(rules, {"hand": ["dmx20-010", "T004", "T005", "T002"],
                      "mana": ["T030"] * 3},
              {}, filler="T003")
    _drive(e, lambda e: e.s.turn >= 2 and len(e.zlist("hand", 0)) == 3
           and len(e.zlist("deck", 0)) == 15,
           summons=["dmx20-010"])
    assert any(e.s.cards[c].defn == "dmx20-010" for c in e.zlist("bz", 0))
    assert len(e.zlist("hand", 0)) == 3
    assert len(e.zlist("deck", 0)) == 15
    before = Counter(["T004", "T005", "T002", "T003", "T003"])
    after = Counter(_defns(e, "hand", 0))
    chosen = before - after
    assert sum(chosen.values()) == 2
    bottom = Counter(_defns(e, "deck", 0)[-2:])
    assert bottom == chosen
