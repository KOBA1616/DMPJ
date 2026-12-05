# -*- coding: utf-8 -*-
"""第709弾の登録形テスト: dm25-039 ブレード・サークル（第743ラウンド）

FORM_001 は T1691 と同一の spell 1 op（遅延誘発: 次の相手のターンに
光以外の攻撃者１体目を破壊）で、id・name・text は公式のもの。alias なし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot709 import (  # noqa: E402
    FORM_T1691, _defns, _run)

FORM_001 = dict(copy.deepcopy(FORM_T1691))
FORM_001["id"] = "dm25-039"
FORM_001["name"] = "ブレード・サークル"


def test_cards709_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm25-039" in rules.cards, "dm25-039 が登録されていない"
    d = rules.cards["dm25-039"]
    assert d.name == FORM_001["name"] and d.cost == 4
    assert d.text == FORM_001["text"]
    # destroy は読み込み時に move（to: graveyard, reason: destroy）へ展開される。
    assert len(d.spell) == 1
    assert d.spell[0]["op"] == "delayed_trigger"
    assert d.spell[0]["effect"][0] == {
        "op": "move", "select": {"ref": "event.subject"},
        "to": "graveyard", "reason": "destroy"}
    assert d.spell[0]["duration"] == "until_next_own_turn_start"
    parse_card(FORM_001, load_tables())


def test_cards709_real_card_destroys_first_nonlight(rules):
    """実カード dm25-039 でも、光以外の１体目の攻撃者が破壊される。"""
    rules = full_rules()
    e, cast, attacked = _run(rules, ["T005"], "T005", spell_id="dm25-039")
    assert cast, "呪文を唱えられなかった"
    assert attacked == ["T005"], attacked
    assert _defns(e, "graveyard", 1) == ["T005"], _defns(e, "graveyard", 1)
    assert _defns(e, "shield", 0) == ["T001"] * 5, _defns(e, "shield", 0)
