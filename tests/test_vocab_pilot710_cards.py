# -*- coding: utf-8 -*-
"""第710弾の登録形テスト: dm06-072 不屈の使徒チーキ・クーレ（第744ラウンド）

FORM_001 は T1692 と同一の trigger 1件（ブロック時に cancel_attack）で、
id・name・text は公式のもの。alias なし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot710 import (  # noqa: E402
    FORM_T1692, _bz_defns, _run)

FORM_001 = dict(copy.deepcopy(FORM_T1692))
FORM_001["id"] = "dm06-072"
FORM_001["name"] = "不屈の使徒チーキ・クーレ"


def test_cards710_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm06-072" in rules.cards, "dm06-072 が登録されていない"
    d = rules.cards["dm06-072"]
    assert d.name == FORM_001["name"] and d.cost == 5
    assert d.text == FORM_001["text"]
    assert d.keywords == ["blocker", "cannot_attack"]
    # キーワード展開で blocker / cannot_attack の static が先頭に2件
    # 追加されるため、読み込み後の abilities は3件（第690弾と同一）。
    assert len(d.abilities) == 3
    assert d.abilities[2]["kind"] == "trigger"
    assert d.abilities[2]["when"] == {"event": "block", "subject": "self"}
    assert d.abilities[2]["effect"] == [{"op": "cancel_attack"}]
    parse_card(FORM_001, load_tables())


def test_cards710_real_card_blocks_without_battle(rules):
    """実カード dm06-072 でも、ブロックするとバトルは行われない。"""
    rules = full_rules()
    e, snapshot = _run(rules, "dm06-072", ("T005", "T005"),
                       card_id="dm06-072")
    assert snapshot is not None
    assert snapshot["turn"] == 2, snapshot
    assert snapshot["attacker_tapped"] is True, snapshot
    assert snapshot["blocker_tapped"] is True, snapshot
    assert snapshot["shields"] == 5, snapshot
    assert _bz_defns(e, 0) == ["dm06-072", "T004"], _bz_defns(e, 0)
    assert _bz_defns(e, 1) == ["T005", "T005"], _bz_defns(e, 1)
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
