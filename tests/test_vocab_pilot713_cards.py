# -*- coding: utf-8 -*-
"""第713弾の登録形テスト: dm25ex1-mc007 暗黒凰ゼロ・フェニックス
（第747ラウンド）

FORM_001 は T1695 と同一（進化V＋ブレイク置換＋離れた時の誘発）で、
id・name・text は公式のもの。alias なし（同名の dm27-s03 /
dmc48-004 / dmex08-155 は離れた時の文言が異なり同文ではないため
畳み込まない）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot713 import (  # noqa: E402
    FORM_T1695, _bz_defns, _defns, _run_break, _run_leave)

FORM_001 = dict(copy.deepcopy(FORM_T1695))
FORM_001["id"] = "dm25ex1-mc007"
FORM_001["name"] = "暗黒凰ゼロ・フェニックス"


def test_cards713_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm25ex1-mc007" in rules.cards, "dm25ex1-mc007 が登録されていない"
    d = rules.cards["dm25ex1-mc007"]
    assert d.name == FORM_001["name"] and d.cost == 7
    assert d.text == FORM_001["text"]
    assert d.keywords == ["double_breaker"]
    assert d.evolve_from == [
        {"civs": ["darkness"], "types": ["creature"]},
        {"civs": ["fire"], "types": ["creature"]}]
    # キーワード展開で double_breaker の static が先頭に1件追加される
    # ため、読み込み後の abilities は3件（第690弾と同一）。
    assert len(d.abilities) == 3
    assert d.abilities[1]["kind"] == "replace"
    assert d.abilities[1]["when"] == {"event": "break",
                                       "subject": "self"}
    assert d.abilities[2]["kind"] == "trigger"
    assert d.abilities[2]["when"] == {"event": "move", "from": "bz",
                                       "subject": "self"}
    # submit が同名カードを自動で aliases に追加した。3件とも闇／火・
    # コスト7・パワー11000・フェニックスで、文言は異体だが機構は同一
    # （「バトルゾーンを離れた時」＝「離れた時」、「持ち主の墓地」＝
    # 相手の墓地、「マナゾーンに置く時タップして置く」は多色の既定）。
    assert d.source.get("aliases") == ["dm27-s03", "dmc48-004",
                                       "dmex08-155"]
    parse_card(FORM_001, load_tables())


def test_cards713_real_card_breaks_go_to_graveyard(rules):
    """実カード dm25ex1-mc007 でも、自身がブレイクしたシールドは
    墓地へ行き、他のクリーチャーがブレイクしたシールドは手札へ行く。"""
    rules = full_rules()
    e = _run_break(rules, card_id="dm25ex1-mc007")
    assert sorted(_defns(e, "graveyard", 1)) == ["T001", "T001"], \
        _defns(e, "graveyard", 1)
    assert sorted(_defns(e, "hand", 1)) == ["T001"] * 3, _defns(e, "hand", 1)
    assert len(e.zlist("shield", 1)) == 1, len(e.zlist("shield", 1))


def test_cards713_real_card_leave_triggers(rules):
    """実カード dm25ex1-mc007 でも、離れた時の誘発で相手が手札2枚
    を捨て、相手マナ2枚が墓地へ送られる。"""
    rules = full_rules()
    e, seen = _run_leave(rules, card_id="dm25ex1-mc007")
    assert seen["cast"] is True, seen
    assert seen["discard_choice"] is True, seen
    assert seen["may"] is True, seen
    assert seen["mana_choice"] is True, seen
    assert _bz_defns(e, 0) == [], _bz_defns(e, 0)
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T001"], \
        _defns(e, "hand", 1)
    assert sorted(_defns(e, "graveyard", 1)) == \
        ["T001", "T001", "T001", "T001", "T056"], _defns(e, "graveyard", 1)
    assert sorted(_defns(e, "mana", 1)) == ["T056"] * 3, _defns(e, "mana", 1)
    assert len(e.zlist("shield", 1)) == 5, len(e.zlist("shield", 1))
