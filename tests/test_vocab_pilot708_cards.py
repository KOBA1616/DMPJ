# -*- coding: utf-8 -*-
"""第708弾の登録形テスト: dm24ex3-rp1s09 哀樹の夜 シンベロム
（第742ラウンド）

FORM_001 は T1690 と同一の 4 abilities（ハイパー差分3件＋マッハファイター
付与 static 1件）で、id・name・text は公式のもの。alias 3件を
source.aliases に畳み込み（dm24ex3-rp1sec07 / dm24rp1-s09 / dm24rp1-sec07。
同名・同文明・同コスト・同パワー・同文を by_product で確認済み）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot708 import (  # noqa: E402
    FORM_T1690, _attack_keys)

FORM_001 = dict(copy.deepcopy(FORM_T1690))
FORM_001["id"] = "dm24ex3-rp1s09"
FORM_001["name"] = "哀樹の夜 シンベロム"


def test_cards708_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm24ex3-rp1s09" in rules.cards, "dm24ex3-rp1s09 が登録されていない"
    d = rules.cards["dm24ex3-rp1s09"]
    assert d.name == FORM_001["name"] and d.cost == 10
    assert d.text == FORM_001["text"]
    # triple_breaker のキーワード展開が static を先頭に追加する。
    assert len(d.abilities) == 5
    assert d.abilities[0] == {"kind": "static", "affects": "self",
                              "mod": {"breaks": 3},
                              "keyword": "triple_breaker"}
    assert d.abilities[4]["kind"] == "static"
    assert d.abilities[4]["mod"] == {
        "allow": [{"action": "attack_creature",
                   "other": {"tapped": False}}]}
    assert d.source.get("aliases") == ["dm24ex3-rp1sec07", "dm24rp1-s09",
                                       "dm24rp1-sec07"]
    parse_card(FORM_001, load_tables())


def test_cards708_real_card_grants_mach_fighter(rules):
    """実カード dm24ex3-rp1s09 でも、味方の T001 はアンタップしている
    T005 を攻撃できる。"""
    rules = full_rules()
    keys = _attack_keys(rules, ["dm24ex3-rp1s09", "T001"])
    assert "attack:T001:T005" in keys, keys
    assert "attack:T001:player" in keys, keys
