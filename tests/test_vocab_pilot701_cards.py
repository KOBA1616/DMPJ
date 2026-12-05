# -*- coding: utf-8 -*-
"""第701弾の登録形テスト: dm26rp1-057 我竜塔第一層 セイント・キャッスル（第735ラウンド）

FORM_001 は T1683 と同一のブレイク置換1件（kind: replace＋zone: shield＋
when {event: break}＋optional: true＋instead 自分を墓地へ）で、id・name・text
は公式のもの。同名別刷りなし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot701 import FORM_T1683, _defns, _run  # noqa: E402

FORM_001 = dict(copy.deepcopy(FORM_T1683))
FORM_001["id"] = "dm26rp1-057"
FORM_001["name"] = "我竜塔第一層 セイント・キャッスル"


def test_cards701_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm26rp1-057" in rules.cards, "dm26rp1-057 が登録されていない"
    d = rules.cards["dm26rp1-057"]
    assert d.name == FORM_001["name"] and d.cost == 1
    assert d.text == FORM_001["text"]
    assert len(d.abilities) == 2  # ブレイク置換＋G城の型ルール
    assert d.source.get("aliases") is None
    parse_card(FORM_001, load_tables())


def test_cards701_real_card_replace():
    """実カード dm26rp1-057 でも、置換すると城が墓地へ、選ばれたシールドが残る。"""
    rules = full_rules()
    e, castle, chosen_cid = _run(rules, True, card_id="dm26rp1-057")
    assert e.s.cards[castle].zone == "graveyard"
    assert e.s.cards[chosen_cid].zone == "shield"
    assert len(e.zlist("shield", 0)) == 4
    assert sorted(_defns(e, "shield", 0)) == ["T001"] * 4
    assert "dm26rp1-057" not in _defns(e, "hand", 0)
