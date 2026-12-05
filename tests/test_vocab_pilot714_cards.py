# -*- coding: utf-8 -*-
"""第714弾の登録形テスト: dmx22b-053 アクア・パトロール
（第748ラウンド）

FORM_001 は T1696 と同一（CIP のシールド置き直し）で、id・name・
text は公式のもの。alias dm15-002 あり（同名・同文明・同コスト・
同パワー・同種族、文言は異体だが機構は同一）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot714 import FORM_T1696, _defns, _run  # noqa: E402


FORM_001 = dict(copy.deepcopy(FORM_T1696))
FORM_001["id"] = "dmx22b-053"
FORM_001["name"] = "アクア・パトロール"


def test_cards714_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmx22b-053" in rules.cards, "dmx22b-053 が登録されていない"
    d = rules.cards["dmx22b-053"]
    assert d.name == FORM_001["name"] and d.cost == 4
    assert d.text == FORM_001["text"]
    assert len(d.abilities) == 1
    assert d.abilities[0]["kind"] == "trigger"
    assert d.abilities[0]["when"] == {"event": "move", "to": "bz",
                                       "subject": "self"}
    assert d.source.get("aliases") == ["dm15-002"]
    parse_card(FORM_001, load_tables())


def test_cards714_real_card_refresh_own(rules):
    """実カード dmx22b-053 でも、自分を選ぶと自分のシールドが
    置き直される。"""
    rules = full_rules()
    e, seen = _run(rules, "you", card_id="dmx22b-053")
    assert seen["summoned"] is True, seen
    assert seen["picked"] is True, seen
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
    assert len(e.zlist("deck", 0)) == 20, len(e.zlist("deck", 0))
    assert sorted(_defns(e, "shield", 0) + _defns(e, "deck", 0)) == \
        ["T001"] * 20 + ["T004"] * 5, \
        _defns(e, "shield", 0) + _defns(e, "deck", 0)
    assert sorted(_defns(e, "shield", 1)) == ["T004"] * 5, \
        _defns(e, "shield", 1)


def test_cards714_real_card_refresh_opponent(rules):
    """実カード dmx22b-053 でも、相手を選ぶと相手のシールドが
    置き直される。"""
    rules = full_rules()
    e, seen = _run(rules, "opp", card_id="dmx22b-053")
    assert seen["summoned"] is True, seen
    assert seen["picked"] is True, seen
    assert sorted(_defns(e, "shield", 0)) == ["T004"] * 5, \
        _defns(e, "shield", 0)
    assert len(e.zlist("shield", 1)) == 5, len(e.zlist("shield", 1))
    assert len(e.zlist("deck", 1)) == 19, len(e.zlist("deck", 1))
    assert sorted(_defns(e, "shield", 1) + _defns(e, "deck", 1)
                  + _defns(e, "hand", 1)) == \
        ["T001"] * 20 + ["T004"] * 5, \
        _defns(e, "shield", 1) + _defns(e, "deck", 1) \
        + _defns(e, "hand", 1)
