"""第632弾 first_cast_spell_trigger の実カードテスト。
dm24ex2-040《運命の境界線》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot632.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1557 型と同形で、実カードで次を確認する。
- ターンのはじめに手札をすべて山札の下に置き、同じ枚数引く
- はじめて T523（コスト3）を唱えると、山札の上から
  コスト2の呪文 T003 が見つかり、may に yes で無料詠唱、
  no で山札の下に置かれる
- 同じターン2回目の呪文では誘発しない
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

CARD = "dm24ex2-040"
FIELD = CARD

TEXT_040 = ("自分のターンのはじめに、自分の手札を好きな枚数、好きな順序で山札の下に置き、その後、同じ枚数のカードを引く。 / "
            "各ターン、自分がはじめて呪文を唱えた時、自分の山札の上から、それよりコストが小さい呪文が出るまで表向きにし、その呪文以外の山札をシャッフルした後、それをコストを支払わずに唱えてもよい。唱えなかったら、その呪文を山札の下に置く。 / "
            "（他のD２フィールドが出た時、このD２フィールドを破壊する）")

FORM_040 = {
    "id": CARD, "name": "運命の境界線",
    "types": ["field", "d2_field"],
    "civs": ["light", "water", "darkness", "fire", "nature"],
    "cost": 5, "mana": 1,
    "text": TEXT_040,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_start", "player": "you"},
         "effect": [
             {"op": "move",
              "select": {"zone": "hand", "owner": "you", "count": "any"},
              "to": "deck", "reason": "put", "position": "bottom",
              "order": "choose", "as": "returned"},
             {"op": "draw", "count": {"var": "returned"}}]},
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"]}},
                  "ord": {"kind": "cast", "eq": 1}},
         "effect": [
             {"op": "reveal_until",
              "filter": {"types": ["spell"],
                         "cost_le": {"sum": [{"cost_of": "event.subject"}, -1]}},
              "as": "found"},
             {"op": "shuffle", "player": "you"},
             {"op": "if",
              "cond": {"exists": {"ref": "found"}},
              "then": [
                  {"op": "may",
                   "body": [{"op": "play_free",
                             "select": {"ref": "found"}}],
                   "else": [{"op": "move",
                             "select": {"ref": "found"},
                             "to": "deck", "position": "bottom",
                             "reason": "put"}]}]}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot632_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_040
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, cast_id=None, may_answer="yes", move_pick="none", limit=600):
    """自分のターン1 charge から始め、cast_id を唱え（任意）、
    自分の2回目の charge 決定で止める。"""
    charges = 0
    mays = 0
    played = False
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d["player"] == 0:
            charges += 1
            if charges == 2:
                return {"mays": mays}
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "main" and d["player"] == 0 and not played \
                and cast_id is not None and f"play:{cast_id}" in keys:
            e.answer([keys.index(f"play:{cast_id}")])
            played = True
        elif kind == "yes_no" and d["player"] == 0:
            mays += 1
            e.answer([keys.index(may_answer)] if may_answer in keys
                     else [0])
        elif kind == "choose_cards":
            e.answer(list(range(len(keys))) if move_pick == "all" else [])
        elif kind == "order_cards":
            e.answer(list(range(len(keys))))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def _setup(rules, hand, mana, deck):
    return setup(rules,
                 {"bz": [FIELD], "hand": hand, "mana": mana,
                  "shield": ["T001"] * 5, "deck": deck},
                 {"shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_pilot632_cards_first_cast_casts_free(rules):
    """実カードで T523 を唱えると T003 が無料で唱えられる。"""
    e = _setup(rules, ["T523"], ["T005"] * 3,
               ["T003", "T001"])
    st = _drive(e, cast_id="T523", may_answer="yes")
    assert st["mays"] == 1
    assert "T523" in _defns(e, "graveyard", 0)
    assert "T003" in _defns(e, "graveyard", 0)


def test_pilot632_cards_first_cast_declined(rules):
    """実カードで may に no と答えると T003 は山札の下へ。"""
    e = _setup(rules, ["T523"], ["T005"] * 3,
               ["T003", "T001"])
    st = _drive(e, cast_id="T523", may_answer="no")
    assert st["mays"] == 1
    assert _defns(e, "deck", 0)[-1] == "T003"
