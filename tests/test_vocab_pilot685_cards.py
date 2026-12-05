# -*- coding: utf-8 -*-
"""第685弾の実カード側: dm26sd1-b010《漢気の2号 ボスカツ》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（水を捨てれば
水の多色が手札から出る）。同名別刷り4件は source.aliases に畳み込み。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm26sd1-b010", "name": "漢気の2号 ボスカツ",
    "types": ["creature"], "civs": ["light", "darkness", "fire"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["メガ・コマンド・ドラゴン", "革命軍", "ハムカツ団"],
    "text": ("スピードアタッカー（このクリーチャーは召喚酔いしない）\n"
             "このクリーチャーが出た時、相手の手札を１枚見ないで選び、捨てさせる。"
             "その捨てたカードと同じ文明を持つ、コスト８以下の多色クリーチャーを１体、"
             "自分の手札から出してもよい。"),
    "keywords": ["speed_attacker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp",
                         "chooser": "random", "count": 1},
              "as": "discarded"},
             {"op": "move",
              "select": {"ref": "discarded", "count": "all"},
              "to": "graveyard", "reason": "discard", "as": "gone"},
             {"op": "may",
              "body": [{"op": "choose",
                        "select": {"zone": "hand", "owner": "you",
                                   "filter": {"types": ["creature"],
                                              "multicolor": True,
                                              "cost_le": 8,
                                              "civs": {"civs_of": {"ref": "gone"}}},
                                   "count": 1},
                        "as": "pick"},
                       {"op": "move",
                        "select": {"ref": "pick", "count": "all"},
                        "to": "bz", "reason": "put"}]},
         ]},
    ],
    "source": {"official": "dm26sd1-b010", "review": "pending",
               "aliases": ["dm24bd1-016", "dm25ex2-cho036",
                           "dm25ex3-tf17", "dm25rp4-t06"]},
}


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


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


def test_pilot685_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot685_cards_matching_multicolor_puts_out():
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm26sd1-b010", "T030"],
               "mana": ["T082", "T004", "T005", "T005", "T005"]},
              {"hand": ["T003", "T003"]},
              filler="T003", deck_size=20)
    _drive(e, lambda e: _in_zone(e, "bz", 0, "T030"),
           summons=["dm26sd1-b010"])
    assert _in_zone(e, "bz", 0, "T030")
    assert _in_zone(e, "bz", 0, "dm26sd1-b010")
    assert len(e.zlist("graveyard", 1)) == 1
