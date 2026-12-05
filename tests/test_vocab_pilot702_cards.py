# -*- coding: utf-8 -*-
"""第702弾の登録形テスト: dm32-065 大作家シバ（第736ラウンド）

FORM_001 は T1684 と同一の破壊誘発1件（when {event: move, from: bz,
to: graveyard, reason: destroy, subject: self}＋may＋choose
{ref: event.was_under, zone: graveyard}＋move to bz）で、id・name・text
は公式のもの。同名別刷りなし。partial には abilities が無いため merge
の上書きは無いが、partial の types は [creature] のみで提出形は
[creature, evolution]＋evolve_from を足す。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot702 import FORM_T1684, _defns, _run  # noqa: E402

FORM_001 = dict(copy.deepcopy(FORM_T1684))
FORM_001["id"] = "dm32-065"
FORM_001["name"] = "大作家シバ"


def test_cards702_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm32-065" in rules.cards, "dm32-065 が登録されていない"
    d = rules.cards["dm32-065"]
    assert d.name == FORM_001["name"] and d.cost == 4 and d.power == 6000
    assert d.text == FORM_001["text"]
    assert d.types == ["creature", "evolution"]
    assert d.evolve_from == {"races": ["ドリームメイト"]}
    # double_breaker のキーワード展開で static が先頭に追加されるため2件
    assert len(d.abilities) == 2
    assert d.abilities[1]["kind"] == "trigger"
    assert d.source.get("aliases") is None
    parse_card(FORM_001, load_tables())


def test_cards702_real_card_may_yes():
    """実カード dm32-065 でも、破壊誘発の may で yes すると進化元が場に出る。"""
    rules = full_rules()
    e, t1684, t613, t1045 = _run(rules, True, card_id="dm32-065")
    assert e.s.cards[t1684].zone == "graveyard"
    assert e.s.cards[t613].zone == "bz"
    assert e.s.cards[t613].under == []
    assert e.s.cards[t1045].zone == "bz"
    assert "dm32-065" in _defns(e, "graveyard", 0)
