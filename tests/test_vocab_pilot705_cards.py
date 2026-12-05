# -*- coding: utf-8 -*-
"""第705弾の登録形テスト: dmrp08-028 エンレメン（第739ラウンド）

FORM_001 は T1687 と同一の 2 abilities（CIP で山札の上から1枚目をマナへ＋
static {affects: {zone: mana, owner: you, filter: {twinpact: true}},
mod: {add_civs: 全5文明}}）で、id・name・text は公式のもの。alias なし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot705 import (  # noqa: E402
    FORM_T1687, _civs, _defns, _drive_to_opponent_turn, ALL_CIVS)

FORM_001 = dict(copy.deepcopy(FORM_T1687))
FORM_001["id"] = "dmrp08-028"
FORM_001["name"] = "エンレメン"


def test_cards705_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmrp08-028" in rules.cards, "dmrp08-028 が登録されていない"
    d = rules.cards["dmrp08-028"]
    assert d.name == FORM_001["name"] and d.cost == 4
    assert d.text == FORM_001["text"]
    assert len(d.abilities) == 2
    assert d.source.get("aliases") is None
    parse_card(FORM_001, load_tables())


def test_cards705_real_card_cip_and_all_civs(rules=None):
    """実カード dmrp08-028 でも CIP で山札の上から1枚目がマナへ行き、
    ツインパクトのマナが全5文明になる。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmrp08-028"], "mana": ["T018", "T001", "T001", "T001"],
               "deck": ["T007"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    summoned = False
    for _ in range(300):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:dmrp08-028" in keys:
            e.answer([keys.index("play:dmrp08-028")])
            summoned = True
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert summoned, "dmrp08-028 を出せなかった"
    assert _defns(e, "bz", 0) == ["dmrp08-028"], _defns(e, "bz", 0)
    assert sorted(_defns(e, "mana", 0)) == ["T001"] * 3 + ["T007", "T018"], \
        _defns(e, "mana", 0)
    assert _civs(e, "T018") == ALL_CIVS, _civs(e, "T018")
    assert _civs(e, "T007") == ["nature"], _civs(e, "T007")
