# -*- coding: utf-8 -*-
"""第715弾の登録形テスト: dm24ex3-001 逆転の使徒エストール
（第749ラウンド）

FORM_001 は T1697 と同一（CIP のシールド枚数比較＋シールド化、
ブレイク置換で自分のクリーチャーをタップ）。id・name・text は公式の
もの。alias dm24rp3-013 あり（同名・同文明・同コスト・同パワー・
同種族・同一 text）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot715 import (  # noqa: E402
    FORM_T1697, _defns, _run_break, _run_cip)


FORM_001 = dict(copy.deepcopy(FORM_T1697))
FORM_001["id"] = "dm24ex3-001"
FORM_001["name"] = "逆転の使徒エストール"


def test_cards715_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm24ex3-001" in rules.cards, "dm24ex3-001 が登録されていない"
    d = rules.cards["dm24ex3-001"]
    assert d.name == FORM_001["name"] and d.cost == 10
    assert d.text == FORM_001["text"]
    assert d.source.get("aliases") == ["dm24rp3-013"]
    parsed = parse_card(FORM_001, load_tables())
    # s_trigger のキーワード展開で static が先頭に1件追加される。
    assert len(parsed.abilities) == 3
    assert parsed.abilities[1]["kind"] == "trigger"
    assert parsed.abilities[2]["kind"] == "replace"


def test_cards715_real_card_cip_shieldizes(rules):
    """実カード dm24ex3-001 でも、相手のシールドが多い時に CIP で
    山札の上から1枚をシールド化する。"""
    rules = full_rules()
    e = _run_cip(rules, 4, 5, card_id="dm24ex3-001")
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
    assert len(e.zlist("deck", 0)) == 19, len(e.zlist("deck", 0))
    assert sorted(_defns(e, "shield", 0)) == ["T001"] + ["T004"] * 4, \
        _defns(e, "shield", 0)


def test_cards715_real_card_replace_taps(rules):
    """実カード dm24ex3-001 でも、ブレイク置換で自分のクリーチャーを
    タップしてシールドを守る。"""
    rules = full_rules()
    e, chosen_cid, tapped_cid = _run_break(rules, True,
                                           card_id="dm24ex3-001")
    assert e.s.cards[chosen_cid].zone == "shield", \
        "置換したはずのシールドがシールドゾーンに残っていない"
    assert len(e.zlist("shield", 0)) == 5
    assert e.s.cards[tapped_cid].defn == "T004"
    assert e.s.cards[tapped_cid].tapped is True, "T004 がタップされていない"
