# -*- coding: utf-8 -*-
"""第683弾: reveal_until_condition — 多色ではないカードが出るまで表向きにし、
表向きにしたカードをすべてマナゾーンに置く。

対象: dm22rp2x-tr5 暴力類 アバレマックス（自然 / コスト6 / パワー6000、
ジュラシック・コマンド・ドラゴン）。text は公式行に一致（by_product
22rp2x.jsonl）。同名別刷り2件（dm22rp2-tr5・dmr21-s05）はいずれも未登録で、
同名・同効果（dmr21-s05 は文言のみ微差: 「このクリーチャーがバトルゾーンに
出た時」「自分のマナゾーンに置く」）。source.aliases に畳み込む。

形: 新語彙なし。確立形の組み合わせのみ。
- 「多色ではないカードが出るまで」は reveal_until {filter: {multicolor:
  false}}（filter キー multicolor は selectors.py の確立形。第181弾で
  multicolor: true の先例がある）。
- 公開したカードは山札に残るため、hit・rest の両方を move {to: mana,
  reason: put} でマナへ送る（hit→rest の連続 move は登録済みカードの
  確立形）。「表向きにしたカードをすべて」なので hit もマナへ行く。
- CIP は when {event: move, to: bz, subject: self}（第551弾）。

テスト上の注意:
- 山札の指定順序は逆順でトップになる（scenario.build が指定カードを
  1枚ずつトップへ移す。第677弾の教訓）。上から [T030, T030, T001] に
  したい場合は deck: ["T001", "T030", "T030"] と書く。
- T030 は光・水の多色（rest 役）、T001 は自然の単色（hit 役）。フィラー
  T003 は水の単色のため、公開がフィラーまで届けば hit になる。
- 召喚は main で行う（自然マナ T001×6。支払いの組み合わせが1通り
  しかないと pay_mana 決定自体が出ない）。CIP の解決は決定を出さない
  ため、停止条件はマナ枚数で取る。
"""
import copy
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1625 = {
    "id": "T1625", "name": "暴力類 アバレマックス型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 6, "power": 6000, "mana": 1,
    "races": ["ジュラシック・コマンド・ドラゴン"],
    "text": ("W・ブレイカー\n"
             "このクリーチャーが出た時、多色ではないカードが出るまで、自分の山札の上からカードを表向きにする。"
             "表向きにしたカードをすべてマナゾーンに置く。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "reveal_until",
              "filter": {"multicolor": False},
              "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "mana", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "mana", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _mana_defns(e, player=0):
    return Counter(e.s.cards[c].defn for c in e.zlist("mana", player))


def _drive(e, stop, summons=None, limit=800):
    summons = list(summons or [])
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and summons:
            want = f"play:{summons[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                summons.pop(0)
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot683_parse():
    d = find(PROTO, "T1625")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1625
    parse_card(d, TABLES)


def test_pilot683_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1625)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot683_invalid_forms():
    bad = copy.deepcopy(FORM_T1625)
    bad["abilities"][0]["effect"][0]["count"] = "one"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1625)
    bad2["abilities"][0]["effect"][1]["reason"] = "bury"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _setup_with_deck(rules, deck):
    return setup(rules,
                 {"hand": ["T1625"], "mana": ["T001"] * 6, "deck": deck},
                 {"shield": ["T001"] * 5},
                 filler="T003", deck_size=20)


def test_pilot683_two_multicolor_then_single(rules):
    """多色2枚を飛ばし、単色で止まる。公開3枚すべてがマナへ行く。"""
    e = _setup_with_deck(rules, ["T001", "T030", "T030"])
    _drive(e, lambda e: len(e.zlist("mana", 0)) == 9, summons=["T1625"])
    assert _mana_defns(e) == Counter({"T001": 7, "T030": 2})
    assert len(e.zlist("deck", 0)) == 15
    assert _in_bz(e, "T1625")


def test_pilot683_single_on_top(rules):
    """1枚目が単色なら rest は空で、1枚だけマナへ行く。"""
    e = _setup_with_deck(rules, ["T001"])
    _drive(e, lambda e: len(e.zlist("mana", 0)) == 7, summons=["T1625"])
    assert _mana_defns(e) == Counter({"T001": 7})
    assert len(e.zlist("deck", 0)) == 15
    assert _in_bz(e, "T1625")


def test_pilot683_three_multicolor_then_single(rules):
    """多色3枚を飛ばし、単色で止まる。公開4枚すべてがマナへ行く。"""
    e = _setup_with_deck(rules, ["T001", "T030", "T030", "T030"])
    _drive(e, lambda e: len(e.zlist("mana", 0)) == 10, summons=["T1625"])
    assert _mana_defns(e) == Counter({"T001": 7, "T030": 3})
    assert len(e.zlist("deck", 0)) == 15
    assert _in_bz(e, "T1625")


def _in_bz(e, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist("bz", 0))
