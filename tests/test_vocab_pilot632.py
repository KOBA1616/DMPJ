"""語彙パイロット第632弾: first_cast_spell_trigger
（《運命の境界線》の「各ターン、自分がはじめて呪文を唱えた時、
自分の山札の上から、それよりコストが小さい呪文が出るまで
表向きにし、その呪文以外の山札をシャッフルした後、それを
コストを支払わずに唱えてもよい。唱えなかったら、その呪文を
山札の下に置く」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 「はじめて呪文を唱えた時」は when {event: cast,
  subject: {owner: you, filter: {types: [spell]}},
  ord: {kind: cast, eq: 1}}（ord は履歴基盤が cast レコードに
  刻むそのプレイヤーの通し番号。「そのターン最初の〜」の確立形）。
- 「それよりコストが小さい呪文が出るまで表向きにする」は
  op reveal_until {filter: {types: [spell],
  cost_le: {sum: [{cost_of: event.subject}, -1]}}}（第503弾の
  reveal_until＋shuffle＋play_free 型。cost_le は式を書ける
  フィルタキー）。
- 「唱えてもよい。唱えなかったら山札の下に置く」は
  if {exists: {ref: found}} → may [play_free] else
  [move → deck bottom]。
- D2フィールドの一意性条項「（他のD２フィールドが出た時、
  このD２フィールドを破壊する）」は events の適用後フックで
  処理されるため、登録済み D2フィールドと同様に能力としては
  書かない（text には残る）。
- ターンのはじめの条項（partial 構築済み）は「好きな枚数」
  count: any＋「好きな順序」order: choose（partial には
  order が無かったため補う）＋ draw count {var: returned}。
- T1557 境界線型（D2フィールド）。試験用呪文は T523
  （火・コスト3・1枚引く）と T003（水・コスト2・2枚引く）。
  山札の上は T001（クリーチャー・rest 役）→ T003 の並び。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1557 = ("自分のターンのはじめに、自分の手札を好きな枚数、好きな順序で山札の下に置き、その後、同じ枚数のカードを引く。 / "
             "各ターン、自分がはじめて呪文を唱えた時、自分の山札の上から、それよりコストが小さい呪文が出るまで表向きにし、その呪文以外の山札をシャッフルした後、それをコストを支払わずに唱えてもよい。唱えなかったら、その呪文を山札の下に置く。 / "
             "（他のD２フィールドが出た時、このD２フィールドを破壊する）")

FORM_1557 = {
    "id": "T1557", "name": "T1557 境界線型",
    "types": ["field", "d2_field"],
    "civs": ["light", "water", "darkness", "fire", "nature"],
    "cost": 5, "mana": 1,
    "text": TEXT_1557,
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

FIELD = "T1557"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot632_parse_and_skeleton():
    d = find(PROTO, "T1557")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1557
    parse_card(d, TABLES)


def test_pilot632_form_matches_json_schema():
    import copy
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1557)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot632_invalid_forms():
    bad = copy.deepcopy(FORM_1557)
    bad["abilities"][1]["when"]["ord"] = {"kind": "summon", "eq": 0}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1557)
    bad["abilities"][1]["effect"][0]["filter"]["cost_le"] = "cheap"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, cast_id=None, may_answer="yes", move_pick="all", limit=600):
    """自分のターン1 charge から始め、cast_id を唱え（任意）、
    自分の2回目の charge 決定で止める。戻り値: may 提示回数と
    choose_cards 提示回数。"""
    charges = 0
    mays = 0
    chooses = 0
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
                return {"mays": mays, "chooses": chooses}
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        # (注: ターンのはじめの move は cast テストでは none で答える。
        #  all にすると手札の T523 まで山札の下に送ってしまう)
        elif kind == "main" and d["player"] == 0 and not played \
                and cast_id is not None and f"play:{cast_id}" in keys:
            e.answer([keys.index(f"play:{cast_id}")])
            played = True
        elif kind == "yes_no" and d["player"] == 0:
            mays += 1
            e.answer([keys.index(may_answer)] if may_answer in keys
                     else [0])
        elif kind == "choose_cards":
            chooses += 1
            if move_pick == "all":
                e.answer(list(range(len(keys))))
            else:
                e.answer([])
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


def test_pilot632_turn_start_moves_all_and_draws(rules):
    """ターンのはじめに手札をすべて山札の下に置き、同じ枚数引く。
    T068 / T077 が手札から消え、山札に入る。"""
    e = _setup(rules, ["T068", "T077"], ["T005"] * 3,
               ["T003", "T001"])
    st = _drive(e, move_pick="all")
    assert st["chooses"] >= 1
    assert "T068" not in _defns(e, "hand", 0)
    assert "T077" not in _defns(e, "hand", 0)
    assert "T068" in _defns(e, "deck", 0)
    assert "T077" in _defns(e, "deck", 0)


def test_pilot632_turn_start_moves_none(rules):
    """0枚選べば手札は動かない。"""
    e = _setup(rules, ["T068", "T077"], ["T005"] * 3,
               ["T003", "T001"])
    st = _drive(e, move_pick="none")
    assert st["chooses"] >= 1
    assert "T068" in _defns(e, "hand", 0)
    assert "T077" in _defns(e, "hand", 0)


def test_pilot632_first_cast_finds_smaller_spell_and_casts_free(rules):
    """はじめて T523（コスト3）を唱えると、山札の上から
    コスト2の呪文 T003 が見つかり、may に yes と答えると
    無料で唱えられる（T003 は墓地へ）。"""
    e = _setup(rules, ["T523"], ["T005"] * 3,
               ["T003", "T001"])
    st = _drive(e, cast_id="T523", may_answer="yes", move_pick="none")
    assert st["mays"] == 1
    assert "T523" in _defns(e, "graveyard", 0)
    assert "T003" in _defns(e, "graveyard", 0)
    assert "T003" not in _defns(e, "deck", 0)


def test_pilot632_first_cast_declined_goes_to_bottom(rules):
    """may に no と答えると、見つけた T003 は山札の下に置かれる。"""
    e = _setup(rules, ["T523"], ["T005"] * 3,
               ["T003", "T001"])
    st = _drive(e, cast_id="T523", may_answer="no", move_pick="none")
    assert st["mays"] == 1
    assert "T523" in _defns(e, "graveyard", 0)
    assert "T003" in _defns(e, "deck", 0)
    assert "T003" not in _defns(e, "graveyard", 0)
    assert _defns(e, "deck", 0)[-1] == "T003"


def test_pilot632_second_cast_same_turn_does_not_trigger(rules):
    """同じターン2回目の呪文では誘発しない。may は最初の1回だけ。"""
    e = _setup(rules, ["T523", "T523"], ["T005"] * 6,
               ["T003", "T001"])
    # 2回目の唱えは main 決定で play:T523 をもう一度選ぶ必要があるため、
    # _drive の cast_id は1回目だけ。2回目は main で自動的に選ぶ。
    st = _drive2(e)
    assert st["mays"] == 1


def _drive2(e, limit=600):
    """T523 を2回唱える専用ドライバ。may は常に no。"""
    charges = 0
    mays = 0
    played = 0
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
                return {"mays": mays, "played": played}
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "main" and d["player"] == 0 and played < 2 \
                and "play:T523" in keys:
            e.answer([keys.index("play:T523")])
            played += 1
        elif kind == "yes_no" and d["player"] == 0:
            mays += 1
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif kind == "choose_cards":
            e.answer([])
        elif kind == "order_cards":
            e.answer(list(range(len(keys))))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")
