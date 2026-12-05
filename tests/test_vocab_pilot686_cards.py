# -*- coding: utf-8 -*-
"""第686弾の実カード側: dm32-018《エンペラー・ニュロン》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（手札進化で
出し、山札の上から [T003, T030, T003] を公開して2枚の T003 が手札に
加わる）。進化召喚は main の play:dm32-018 の後に choose_evo_source が
出る（第150弾の _play_drive 形）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm32-018", "name": "エンペラー・ニュロン",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["サイバーロード"],
    "text": ("手札進化-水のクリーチャーを１体自分の手札から選び、このクリーチャーを"
             "その上に重ねつつバトルゾーンに出す。\n"
             "このクリーチャーをバトルゾーンに出した時、自分の山札の上から、同じ名前の"
             "カードが２枚出るまで表向きにする。その２枚を自分の手札に加え、その後山札を"
             "シャッフルする。"),
    "evolve_zone": "hand",
    "evolve_from": {"civs": ["water"]},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "reveal_until", "same_name": 2,
              "as": "pair", "rest_as": "shown_rest"},
             {"op": "move",
              "select": {"ref": "pair", "count": "all"},
              "to": "hand", "reason": "put"},
             {"op": "shuffle"},
         ]},
    ],
    "source": {"official": "dm32-018", "review": "pending"},
}


def _hand_defns(e, player):
    return [e.s.cards[c].defn for c in e.zlist("hand", player)]


def _drive(e, stop, limit=800):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_evo_source":
            pick = next(i for i, k in enumerate(keys) if k.startswith("T030"))
            e.answer([pick])
        elif kind == "main" and d.get("player") == 0:
            want = "play:dm32-018"
            if want in keys:
                e.answer([keys.index(want)])
                if stop(e):
                    return
                continue
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
        elif kind == "block":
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


def test_pilot686_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot686_cards_pair_found_goes_to_hand():
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm32-018", "T030"],
               "mana": ["T003", "T003", "T003", "T003", "T003"],
               "deck": ["T003", "T030", "T003"]},
              {},
              filler="T001", deck_size=20, deck_left=[3, None])
    _drive(e, lambda e: _hand_defns(e, 0) == ["T003", "T003"])
    assert _hand_defns(e, 0) == ["T003", "T003"]
    assert any(e.s.cards[c].defn == "dm32-018" for c in e.zlist("bz", 0))
    assert len(e.zlist("deck", 0)) == 1
    assert e.s.cards[e.zlist("deck", 0)[0]].defn == "T030"
