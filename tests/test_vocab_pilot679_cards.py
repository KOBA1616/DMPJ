# -*- coding: utf-8 -*-
"""第679弾の実カード側: dmc61-003《コマンダー・テクノバスター》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（相手のターン
開始ドローへの追随）。同名別刷り dm20-002 は source.aliases に畳み込む。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dmc61-003", "name": "コマンダー・テクノバスター",
    "types": ["creature"], "civs": ["water"],
    "cost": 7, "power": 6000, "mana": 1,
    "races": ["キカイヒーロー"],
    "text": ("相手がカードを引く時、それと同じ枚数のカードを引いてもよい。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "draw", "player": "opp"},
         "effect": [{"op": "may",
                     "body": [{"op": "draw", "count": 1}]}]},
    ],
    "source": {"official": "dmc61-003", "review": "pending",
               "aliases": ["dm20-002"]},
}


def _drive(e, stop, choose=None, play=None, attack_with=None, attack_key=None,
           attacker=0, yes_no=0, limit=800):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_cards" and choose is not None:
            ans = choose(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "main" and play is not None:
            ans = play(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "attack" and attack_with is not None and e.s.active == attacker:
            prefix = attack_key or f"attack:{attack_with}:"
            hit = next((i for i, k in enumerate(keys) if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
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
            e.answer([yes_no])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot679_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot679_cards_mirror_turn_draw():
    rules = full_rules()
    e = setup(rules, {"bz": ["dmc61-003"]}, {})
    deck0_before = len(e.zlist("deck", 0))
    deck1_before = len(e.zlist("deck", 1))
    _drive(e, lambda e: len(e.zlist("hand", 0)) == 1)
    assert len(e.zlist("hand", 0)) == 1
    assert len(e.zlist("hand", 1)) == 1
    assert len(e.zlist("deck", 0)) == deck0_before - 1
    assert len(e.zlist("deck", 1)) == deck1_before - 1
