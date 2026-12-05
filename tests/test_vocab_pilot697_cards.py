# -*- coding: utf-8 -*-
"""第697弾の登録形テスト: dm27-018 晶鎧亜スペクトライト（第731ラウンド）

FORM_001 は T1669 と同一の能力（attack 誘発＋may 文明別タップ5件＋
相手全タップ＋相手シールド1枚墓地）で、id・name・text は公式のもの。
alias なし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot697 import (  # noqa: E402
    ATTACK_TRIGGER, CIVS, _bz_defns, _bz_tapped, _defns,
    _generic, _tapped_mana_by_civ)

FORM_001 = {
    "id": "dm27-018", "name": "晶鎧亜スペクトライト",
    "types": ["creature"],
    "civs": ["light", "water", "darkness", "fire", "nature"],
    "cost": 7, "power": 11000, "mana": 1,
    "races": ["スピリット・クォーツ", "ロスト・クルセイダー"],
    "keywords": ["double_breaker"],
    "abilities": [copy.deepcopy(ATTACK_TRIGGER)],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーが攻撃する時、自分のマナゾーンにある光、水、"
             "闇、火、自然のカードをそれぞれ１枚ずつタップしてもよい。"
             "そうした場合、バトルゾーンにある相手のクリーチャーをすべて"
             "タップし、相手のシールドを１枚選んで墓地に置く。"
             "(まず何を攻撃するか選んでから、タップするクリーチャーを選ぶ)\n"
             "W・ブレイカー"),
}


def test_cards697_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm27-018" in rules.cards, "dm27-018 が登録されていない"
    d = rules.cards["dm27-018"]
    trig = [a for a in d.abilities
            if a["kind"] == "trigger"
            and a.get("when", {}).get("event") == "attack"]
    assert len(trig) == 1
    assert d.name == FORM_001["name"] and d.cost == 7 and d.power == 11000
    assert d.text == FORM_001["text"]
    parse_card(FORM_001, load_tables())


def test_cards697_real_card_attack_effect():
    """実カード dm27-018 でも攻撃時に文明別タップ＋相手全タップ＋
    シールド1枚墓地が起きる。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm27-018"],
               "mana": ["T1670", "T1671", "T1672", "T1673", "T1674",
                        "T1670", "T1671"],
               "shield": ["T001"] * 5},
              {"bz": ["T1675", "T1676"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    effect = None
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if effect is not None and kind == "charge" and d.get("player") == 1:
            break
        if kind == "choose_shields" and attacked and effect is None:
            effect = {
                "tapped_mana": _tapped_mana_by_civ(e, 0),
                "opp_tapped": _bz_tapped(e, 1),
                "shields": len(e.zlist("shield", 1)),
                "graveyard": len(e.zlist("graveyard", 1)),
            }
            e.answer(list(range(d["min"])))
            continue
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            hand = _defns(e, "hand", 0)
            if "dm27-018" in hand:
                e.answer([keys.index("play:dm27-018")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "attack" and d.get("player") == 0 \
                and "attack:dm27-018:player" in keys:
            e.answer([keys.index("attack:dm27-018:player")])
            attacked = True
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "attack" and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    assert effect is not None
    for civ in CIVS:
        assert effect["tapped_mana"].get(civ, 0) == 1, \
            f"{civ} のタップ済みマナが1枚でない: {effect['tapped_mana']}"
    assert all(effect["opp_tapped"].values())
    assert effect["shields"] == 4
    assert effect["graveyard"] >= 1
    assert "dm27-018" in _bz_defns(e, 0)
    assert len(e.zlist("shield", 1)) == 2
