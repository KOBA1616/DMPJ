# -*- coding: utf-8 -*-
"""第683弾の実カード側: dm22rp2x-tr5《暴力類 アバレマックス》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（多色2枚を
飛ばし単色で止まり、公開3枚すべてがマナへ行く）。同名別刷り2件は
source.aliases に畳み込み。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm22rp2x-tr5", "name": "暴力類 アバレマックス",
    "types": ["creature"], "civs": ["nature"],
    "cost": 6, "power": 6000, "mana": 1,
    "races": ["ジュラシック・コマンド・ドラゴン"],
    "text": ("W・ブレイカー\n"
             "このクリーチャーが出た時、多色ではないカードが出るまで、自分の山札の上からカードを表向きにする。"
             "表向きにしたカードをすべてマナゾーンに置く。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "reveal_until",
              "filter": {"multicolor": False},
              "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "mana", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "mana", "reason": "put"},
         ]},
    ],
    "source": {"official": "dm22rp2x-tr5", "review": "pending",
               "aliases": ["dm22rp2-tr5", "dmr21-s05"]},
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


def test_pilot683_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot683_cards_two_multicolor_then_single():
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm22rp2x-tr5"], "mana": ["T001"] * 6,
               "deck": ["T001", "T030", "T030"]},
              {"shield": ["T001"] * 5},
              filler="T003", deck_size=20)
    _drive(e, lambda e: len(e.zlist("mana", 0)) == 9,
           summons=["dm22rp2x-tr5"])
    assert Counter(e.s.cards[c].defn for c in e.zlist("mana", 0)) == \
        Counter({"T001": 7, "T030": 2})
    assert len(e.zlist("deck", 0)) == 15
    assert any(e.s.cards[c].defn == "dm22rp2x-tr5"
               for c in e.zlist("bz", 0))
