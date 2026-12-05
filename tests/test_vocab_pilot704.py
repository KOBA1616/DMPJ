# -*- coding: utf-8 -*-
"""第704弾: civilization_choice — 文明をひとつ選び、選んだ文明の自分の
クリーチャーを１体バトルゾーンからマナゾーンに置いてもよい。そうした場合、
その文明でコストが自分のマナゾーンのカード枚数以下のクリーチャーを１体、
自分のマナゾーンからバトルゾーンに出す。

対象: dmx01-010 母なる紋章（自然 / コスト3、呪文）。text は公式行に一致
（by_product x01.jsonl）。同名別刷り dm24-030 / dmc57-027
（同名・同文明・同コスト。24/c57 版の text は「そのクリーチャーと文明が
同じで、コストが自分のマナゾーンにあるカードの枚数と同じかそれ以下」と
あり、dmx01-010 版と同義）。

新語彙なし。形は既存語彙の組み合わせ:
- choose_civ（as: c、第691弾の確立形）で文明を選ぶ。
- may の body で choose（bz の選んだ文明クリーチャー）＋ move
  {to: mana, reason: put, as: moved}。「置いてもよい」は may、
  「そうした場合」は if {exists: {ref: moved}}（第688弾の形）。
- 第2の choose はマナゾーンから filter {types: [creature],
  civs: {declared: c}, cost_le: {count: {zone: mana, owner: you}}}
  （cost_le の count 式は第182・525弾の確立形）。マナ枚数は
  移動後の枚数で評価される（移動したクリーチャーも含む）。
- move {to: bz, reason: put} で出す。

テスト上の注意:
- choose は候補1枚だと決定が出ず自動適用される（第692弾）。bz の
  選択は候補1枚のため決定が出ないことがある。ドライバは決定の
  出現に依存せず、choose_cards が出たら拾う形にする。
- may は kind "yes_no" で来る。yes/no は key 名で選ぶ。
- 唱えは main 決定の play:T1686。pay_mana は3枚すべて答える。
- 停止は相手ターン開始（e.s.turn >= 2）で取る。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1686 = {
    "id": "T1686", "name": "母なる紋章型",
    "types": ["spell"], "civs": ["nature"],
    "cost": 3, "mana": 1,
    "text": ("文明をひとつ選ぶ。バトルゾーンにある自分の、選んだ文明を持つクリーチャーを１体、"
             "マナゾーンに置いてもよい。そうした場合、その文明と、自分のマナゾーンにあるカードの"
             "枚数以下のコストを持つクリーチャーを１体、自分のマナゾーンからバトルゾーンに出す。"),
    "spell": [
        {"op": "choose_civ", "as": "c"},
        {"op": "may", "body": [
            {"op": "choose",
             "select": {"zone": "bz", "owner": "you",
                        "filter": {"types": ["creature"],
                                   "civs": {"declared": "c"}}},
             "as": "target"},
            {"op": "move", "select": {"ref": "target"},
             "to": "mana", "reason": "put", "as": "moved"},
        ]},
        {"op": "if", "cond": {"exists": {"ref": "moved"}}, "then": [
            {"op": "choose",
             "select": {"zone": "mana", "owner": "you",
                        "filter": {"types": ["creature"],
                                   "civs": {"declared": "c"},
                                   "cost_le": {"count": {"zone": "mana",
                                                        "owner": "you"}}}},
             "as": "out"},
            {"op": "move", "select": {"ref": "out"},
             "to": "bz", "reason": "put"},
        ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot704_parse():
    d = find(PROTO, "T1686")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1686
    parse_card(d, TABLES)


def test_pilot704_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1686)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot704_invalid_forms():
    bad = copy.deepcopy(FORM_T1686)
    del bad["spell"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1686)
    del bad["spell"][1]["body"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _run(rules, may_answer="yes", card_id="T1686", max_steps=300):
    """T1686 を唱え、文明に nature を選び、may に may_answer で答える。
    相手ターン開始（turn >= 2）で返す。"""
    e = setup(rules,
              {"hand": [card_id],
               "mana": ["T007", "T001", "T001"],
               "bz": ["T001"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cast = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn >= 2:
            return e
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and f"play:{card_id}" in keys:
            e.answer([keys.index(f"play:{card_id}")])
            cast = True
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "choose_civ":
            assert cast, "唱える前に choose_civ が出た"
            e.answer([keys.index("civ:nature")])
        elif kind == "yes_no":
            e.answer([keys.index(may_answer)])
        elif kind == "choose_cards":
            # bz の選択は候補1枚のため決定が出ないことがある。出た場合は
            # T001（bz）→ T007（mana）の順に拾う。
            if any(k.startswith("mana:T007") for k in keys):
                e.answer([keys.index(next(
                    k for k in keys if k.startswith("mana:T007")))])
            elif any(k.startswith("bz:T001") for k in keys):
                e.answer([keys.index(next(
                    k for k in keys if k.startswith("bz:T001")))])
            else:
                e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("唱えの解決に到達しなかった")


def test_pilot704_may_yes_swaps_creature(rules):
    """may yes: bz の T001 がマナへ、マナの T007 が bz へ。"""
    e = _run(rules, "yes")
    assert _defns(e, "bz", 0) == ["T007"], _defns(e, "bz", 0)
    assert sorted(_defns(e, "mana", 0)) == ["T001", "T001", "T001"], \
        _defns(e, "mana", 0)
    assert _defns(e, "hand", 0) == []
    assert _defns(e, "graveyard", 0) == ["T1686"], _defns(e, "graveyard", 0)


def test_pilot704_may_no_keeps_board(rules):
    """may no: bz・マナともに変わらず、呪文だけ墓地へ。"""
    e = _run(rules, "no")
    assert _defns(e, "bz", 0) == ["T001"], _defns(e, "bz", 0)
    assert sorted(_defns(e, "mana", 0)) == ["T001", "T001", "T007"], \
        _defns(e, "mana", 0)
    assert _defns(e, "graveyard", 0) == ["T1686"], _defns(e, "graveyard", 0)
