# -*- coding: utf-8 -*-
"""第712弾の登録形テスト: dmc44-030 神滅海王グラン・ベルゼ（第746ラウンド）

FORM_001 は T1694 と同一（attack_unblocked 誘発: 文明選択＋全捨て＋
捨てた枚数だけシールドを見る）で、id・name・text は公式のもの。
alias dm24-035 あり。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot712 import (  # noqa: E402
    FORM_T1694, _bz_defns, _defns, _run)

FORM_001 = dict(copy.deepcopy(FORM_T1694))
FORM_001["id"] = "dmc44-030"
FORM_001["name"] = "神滅海王グラン・ベルゼ"


def test_cards712_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmc44-030" in rules.cards, "dmc44-030 が登録されていない"
    d = rules.cards["dmc44-030"]
    assert d.name == FORM_001["name"] and d.cost == 7
    assert d.text == FORM_001["text"]
    assert d.keywords == ["double_breaker"]
    # キーワード展開で double_breaker の static が先頭に1件追加される
    # ため、読み込み後の abilities は2件（第690弾と同一）。
    assert len(d.abilities) == 2
    assert d.abilities[1]["kind"] == "trigger"
    assert d.abilities[1]["when"] == {"event": "attack_unblocked",
                                       "subject": "self"}
    assert d.source.get("aliases") == ["dm24-035"]
    parse_card(FORM_001, load_tables())


def test_cards712_real_card_discards_two(rules):
    """実カード dmc44-030 でも、闇を選ぶと相手の闇の手札2枚が捨て
    られ、シールドを2枚見る。"""
    rules = full_rules()
    e, seen = _run(rules, "darkness", card_id="dmc44-030")
    assert seen["civ_choice"] is True, seen
    assert seen["may"] is True, seen
    assert seen["look_min"] == 2, seen
    assert sorted(_defns(e, "hand", 1)) == ["T001"] * 5, _defns(e, "hand", 1)
    assert sorted(_defns(e, "graveyard", 1)) == ["T056", "T056"], _defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 1)) == 3, len(e.zlist("shield", 1))
