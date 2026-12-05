# -*- coding: utf-8 -*-
"""第703弾の登録形テスト: dm23ex3-010 先導のクリス アジャリ（第737ラウンド）

FORM_001 は T1685 と同一（パワー静的＋ブレイク置換＋バトル勝利置換）で、
id・name・text は公式のもの。同名別刷りなし。partial のパワー静的は
submit の merge_split で先頭に来て重複除去されるため、登録形は提出形と
同一になる。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot703 import (  # noqa: E402
    FORM_T1685, _defns, _run_battle, _run_break)

FORM_001 = dict(copy.deepcopy(FORM_T1685))
FORM_001["id"] = "dm23ex3-010"
FORM_001["name"] = "先導のクリス アジャリ"


def test_cards703_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm23ex3-010" in rules.cards, "dm23ex3-010 が登録されていない"
    d = rules.cards["dm23ex3-010"]
    assert d.name == FORM_001["name"] and d.cost == 6 and d.power == 3000
    assert d.text == FORM_001["text"]
    assert d.civs == []
    assert d.keywords == ["powered_breaker"]
    # powered_breaker のキーワード展開で static が先頭に追加されるため4件
    assert len(d.abilities) == 4
    assert [a["kind"] for a in d.abilities] == [
        "static", "static", "replace", "replace"]
    assert d.abilities[2]["when"]["event"] == "break"
    assert d.abilities[3]["when"]["event"] == "battle_win"
    assert d.source.get("aliases") is None
    parse_card(FORM_001, load_tables())


def test_cards703_real_card_break_mill():
    """実カード dm23ex3-010 でも、ブレイク置換でミル2枚になる。"""
    rules = full_rules()
    e, t1685, chosen_cid = _run_break(rules, card_id="dm23ex3-010")
    assert e.s.cards[chosen_cid].zone == "shield"
    assert len(e.zlist("shield", 1)) == 5
    assert _defns(e, "graveyard", 1) == ["T001", "T001"]
    assert len(e.zlist("deck", 1)) == 17
    assert e.s.cards[t1685].zone == "bz"


def test_cards703_real_card_battle_win_mill():
    """実カード dm23ex3-010 でも、バトル勝利置換でミル2枚になる。"""
    rules = full_rules()
    e, t1685, t001 = _run_battle(rules, card_id="dm23ex3-010")
    assert e.s.cards[t001].zone == "graveyard"
    assert e.s.cards[t1685].zone == "bz"
    assert _defns(e, "graveyard", 1) == ["T001", "T001", "T001"]
    assert len(e.zlist("deck", 1)) == 16
    assert len(e.zlist("shield", 0)) == 4
