"""第637弾 ability_history_condition の実カードテスト。
dm24ex4-013《聖鎧亜キング・アルカディアスP'S》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot637.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias 2件畳み込み）。
実挙動は T1562 型と同形で、実カードで次を確認する。
- 相手ターン1: 1体目の非多色クリーチャーは墓地へ置換、2体目と多色は出る
- 相手ターン2（印は消えている）: 非多色クリーチャーは再び墓地へ置換
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm24ex4-013"

FORM_013 = {
    "id": CARD, "name": "聖鎧亜キング・アルカディアスP'S",
    "types": ["creature", "evolution"], "civs": ["light", "darkness"],
    "cost": 7, "power": 9000,
    "races": ["エンジェル・コマンド", "ロスト・クルセイダー"], "mana": 1,
    "evolve_from": {"multicolor": True},
    "text": ("進化：多色クリーチャー１体の上に置く。\nＷ・ブレイカー\n"
             "相手の、多色ではないクリーチャーが出る時、このターン中に相手のクリーチャーが１体も《聖鎧亜キング・アルカディアスP'S》の能力によって墓地に置かれていなければ、かわりにそのクリーチャーを墓地に置く。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"],
                                         "multicolor": False}}},
         "if": {"not": {"self_marked": "arcadia_put"}},
         "instead": [
             {"op": "mark", "name": "arcadia_put", "of_self": True},
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "graveyard", "reason": "put"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot637_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_013
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot637_cards_replace_once_per_turn(rules):
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5},
              {"hand": ["T001", "T001", "T030", "T001"],
               "mana": ["T001"] * 6 + ["T030"] * 2,
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    plays_t1 = ["T001", "T001", "T030"]
    plays_t2 = ["T001"]
    state1 = None
    played = 0
    for _ in range(300):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if state1 is None and e.s.turn == 3:
            state1 = (sorted(_defns(e, "bz", 1)),
                      sorted(_defns(e, "graveyard", 1)))
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if played >= 4 and e.s.turn == 4 and kind != "pay_mana":
            assert state1 is not None
            bz1, grave1 = state1
            assert bz1 == ["T001", "T030"], bz1
            assert grave1 == ["T001"], grave1
            assert sorted(_defns(e, "bz", 1)) == ["T001", "T030"]
            assert sorted(_defns(e, "graveyard", 1)) == ["T001", "T001"]
            assert CARD in _defns(e, "bz", 0)
            return
        if kind == "main" and d["player"] == 1:
            want = plays_t1 if e.s.turn == 2 else plays_t2
            idx = played if e.s.turn == 2 else played - 3
            if idx < len(want) and f"play:{want[idx]}" in keys:
                e.answer([keys.index(f"play:{want[idx]}")])
                played += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("出場の解決を確認できなかった")
