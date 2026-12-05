# -*- coding: utf-8 -*-
"""第711弾の登録形テスト: dmrp02-s06 マキャベリ・シュバルツ（第745ラウンド）

FORM_001 は T1693 と同一（NEO攻撃誘発＋破壊置換2個）で、id・name・
text は公式のもの。alias なし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot711 import (  # noqa: E402
    FORM_T1693, _bz_defns, _defns, _run)

FORM_001 = dict(copy.deepcopy(FORM_T1693))
FORM_001["id"] = "dmrp02-s06"
FORM_001["name"] = "マキャベリ・シュバルツ"


def test_cards711_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmrp02-s06" in rules.cards, "dmrp02-s06 が登録されていない"
    d = rules.cards["dmrp02-s06"]
    assert d.name == FORM_001["name"] and d.cost == 6
    assert d.text == FORM_001["text"]
    assert d.keywords == ["double_breaker"]
    # キーワード展開で double_breaker の static が先頭に1件追加される
    # ため、読み込み後の abilities は4件（第690弾と同一）。
    assert len(d.abilities) == 4
    assert d.abilities[1]["kind"] == "trigger"
    assert d.abilities[2]["kind"] == "replace"
    assert d.abilities[2]["when"]["subject"] == "self"
    assert d.abilities[3]["kind"] == "replace"
    assert d.abilities[3]["when"]["subject"] == {
        "owner": "you", "filter": {"evolution": True}}
    parse_card(FORM_001, load_tables())


def test_cards711_real_card_replaces_with_sacrifice(rules):
    """実カード dmrp02-s06 でも、他の自分の進化クリーチャーの破壊を
    身代わりで置換できる。"""
    rules = full_rules()
    e, cast, seen = _run(rules, "T077", replace=True,
                         card_id="dmrp02-s06",
                         own_bz=("dmrp02-s06", "T077", "T001", "T001"))
    assert cast, "T056 を唱えられなかった"
    assert seen["replacement"] is True, seen
    assert seen["victim_options"] is not None, seen
    assert not any(k.startswith("bz:T077:") for k in seen["victim_options"]), seen
    assert not any(k.startswith("bz:dmrp02-s06:") for k in seen["victim_options"]), seen
    assert _bz_defns(e, 0) == ["dmrp02-s06", "T077", "T001"], _bz_defns(e, 0)
    assert _defns(e, "graveyard", 0) == ["T001"], _defns(e, "graveyard", 0)
