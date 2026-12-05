# -*- coding: utf-8 -*-
"""第696弾の登録形テスト: dm22ex1-cho17 禁断のモモキングダム（第730ラウンド）

FORM_001 は T1663 と同一の能力3件（partial の2件＋新誘発 evolve_base＋
top: self＋if count under_of self == 3→destroy cost_le: 9）で、id・name・
text は公式のもの。alias promoy20-cp08 は source.aliases に畳み込む。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot696 import DESTROY_TRIGGER, LOCK_STATIC, PUT_UNDER_TRIGGER  # noqa: E402

TABLES = load_tables()

FORM_001 = {
    "id": "dm22ex1-cho17", "name": "禁断のモモキングダム",
    "types": ["creature", "evolution"], "civs": ["darkness", "fire"],
    "cost": 4, "power": 9999, "mana": 1,
    "races": ["ジョーカーズ", "禁断", "レクスターズ"],
    "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["darkness"]},
                               {"civs": ["fire"]}]},
    "keywords": ["double_breaker"],
    "abilities": [copy.deepcopy(PUT_UNDER_TRIGGER),
                  copy.deepcopy(LOCK_STATIC),
                  copy.deepcopy(DESTROY_TRIGGER)],
    "text": ("スター進化：レクスターズ、闇のクリーチャー、または火の"
             "クリーチャー１体の上に置く。（このクリーチャーが離れる時、"
             "かわりに一番上のカードが離れる）\n自分の他のレクスターズが"
             "出た時、自分の山札の上から１枚目を表向きにしてこの"
             "クリーチャーの下に置いてもよい。\nこのクリーチャーは、"
             "カードが４枚以上含まれていなければ、攻撃できず、相手に"
             "選ばれない。\nこのクリーチャーに含まれるカードが４枚に"
             "なった時、相手のコスト９以下のクリーチャーを１体破壊する。\n"
             "W・ブレイカー"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def test_cards696_parse():
    rules = full_rules()
    assert "dm22ex1-cho17" in rules.cards, "dm22ex1-cho17 が登録されていない"
    d = rules.cards["dm22ex1-cho17"]
    # キーワード展開で static が先頭に入るため添字は使わず when で探す。
    trig = [a for a in d.abilities
            if a["kind"] == "trigger"
            and a.get("when", {}).get("event") == "evolve_base"]
    assert len(trig) == 1
    assert trig[0]["when"]["top"] == "self"
    assert d.name == FORM_001["name"] and d.cost == 4 and d.power == 9999
    assert d.star is True
    assert d.text == FORM_001["text"]
    parse_card(FORM_001, TABLES)


def test_cards696_real_card_triggers_at_under_3(rules):
    """実カード dm22ex1-cho17 でも下が3枚になった時に破壊誘発が起きる。"""
    e = setup(rules,
              {"hand": ["dm22ex1-cho17", "T1664", "T1664"],
               "mana": ["T1667"] * 6 + ["T1668"] * 3,
               "bz": ["T1664"], "shield": ["T001"] * 5},
              {"bz": ["T1665", "T1666"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = 0
    for _ in range(120):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if "T1665" in _defns(e, "graveyard", 1):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            hand = _defns(e, "hand", 0)
            if "dm22ex1-cho17" in hand:
                e.answer([keys.index("play:dm22ex1-cho17")])
            elif played < 2 and "T1664" in hand:
                e.answer([keys.index("play:T1664")])
                played += 1
            else:
                e.answer([keys.index("pass")])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            tgt = [k for k in keys if "T1665" in k]
            assert tgt, f"破壊の選択肢に T1665 が無い: {keys}"
            e.answer([keys.index(tgt[0])])
        elif kind == "attack" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert "T1665" in _defns(e, "graveyard", 1)
    assert "T1666" in _defns(e, "bz", 1)
    m = [c for c in e.zlist("bz", 0)
         if e.s.cards[c].defn == "dm22ex1-cho17"]
    assert m and len(e.s.cards[m[0]].under) == 3
