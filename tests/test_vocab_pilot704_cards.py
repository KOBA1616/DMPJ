# -*- coding: utf-8 -*-
"""第704弾の登録形テスト: dmx01-010 母なる紋章（第738ラウンド）

FORM_001 は T1686 と同一の spell 3 op（choose_civ＋may の入れ替え＋
if exists のマナからの出し）で、id・name・text は公式のもの。alias
dm24-030 / dmc57-027 を source.aliases に畳み込み。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot704 import (  # noqa: E402
    FORM_T1686, _defns, _run)

FORM_001 = dict(copy.deepcopy(FORM_T1686))
FORM_001["id"] = "dmx01-010"
FORM_001["name"] = "母なる紋章"


def test_cards704_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmx01-010" in rules.cards, "dmx01-010 が登録されていない"
    d = rules.cards["dmx01-010"]
    assert d.name == FORM_001["name"] and d.cost == 3
    assert d.text == FORM_001["text"]
    assert len(d.spell) == 3
    assert d.source.get("aliases") == ["dm24-030", "dmc57-027"]
    parse_card(FORM_001, load_tables())


def test_cards704_real_card_swaps_creature():
    """実カード dmx01-010 でも、may yes で bz の T001 とマナの T007 が入れ替わる。"""
    rules = full_rules()
    e = _run(rules, "yes", card_id="dmx01-010")
    assert _defns(e, "bz", 0) == ["T007"], _defns(e, "bz", 0)
    assert sorted(_defns(e, "mana", 0)) == ["T001", "T001", "T001"], \
        _defns(e, "mana", 0)
    assert _defns(e, "graveyard", 0) == ["dmx01-010"], _defns(e, "graveyard", 0)
