# -*- coding: utf-8 -*-
"""第700弾の登録形テスト: dm23ex2-cho011 神の試練（第734ラウンド）

FORM_001 は T1682 と同一の spell 4 op（reveal_until same_cost 2＋
全公開時の extra_turn・no_lose＋公開カード全手札加え）で、id・name・text
は公式のもの。alias dm22rp1-tr8 / dmex15-b014 を source.aliases に畳み込み。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot700 import (  # noqa: E402
    FORM_T1682, _deck_defns, _drive_past_charge_to_main,
    _hand_defns, _has_no_lose)

FORM_001 = dict(copy.deepcopy(FORM_T1682))
FORM_001["id"] = "dm23ex2-cho011"
FORM_001["name"] = "神の試練"


def test_cards700_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dm23ex2-cho011" in rules.cards, "dm23ex2-cho011 が登録されていない"
    d = rules.cards["dm23ex2-cho011"]
    assert d.name == FORM_001["name"] and d.cost == 5
    assert d.text == FORM_001["text"]
    assert len(d.spell) == 4
    assert d.source.get("aliases") == ["dm22rp1-tr8", "dmex15-b014"]
    parse_card(FORM_001, load_tables())


def test_cards700_real_card_all_revealed():
    """実カード dm23ex2-cho011 でも、全公開時に追加ターン＋no_lose が付く。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm23ex2-cho011"],
               "mana": ["T003"] * 5,
               "deck": ["T010", "T004", "T003"]},
              {},
              filler="T001", deck_size=20, deck_left=[3, None])
    # ドライバは T1682 の唱えキーを見るため、実カード用に手動で回す。
    cast = False
    for _ in range(800):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and cast:
            assert d["player"] == 0
            assert sorted(_hand_defns(e, 0)) == ["T003", "T004", "T010"]
            assert _deck_defns(e, 0) == []
            assert _has_no_lose(e, 0)
            _drive_past_charge_to_main(e, d)
            assert sorted(_hand_defns(e, 0)) == ["T003", "T004", "T010"]
            assert _deck_defns(e, 0) == []
            return
        if kind == "main" and d["player"] == 0 and not cast \
                and "play:dm23ex2-cho011" in keys:
            e.answer([keys.index("play:dm23ex2-cho011")])
            cast = True
            continue
        if kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                     else list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("追加ターンの charge に到達しなかった")
