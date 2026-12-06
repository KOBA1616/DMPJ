# -*- coding: utf-8 -*-
"""第723弾: nth_summon_cost_reduction（各ターン2体目に召喚する
クリーチャーのコストを最大2少なくしてもよい）

対象: T1705 ピーチ型（自然、クリーチャー、コスト3、パワー2000、
ワイルド・ベジーズ／スノーフェアリー）。実カードは
dmr19-083 剛勇妖精ピーチ・プリンセス（alias dm27-052 /
dmx11-063 は表記差のみで同義）。

形: 新語彙なし（既存語彙の組み合わせ）。静的コスト軽減に
「このターンに召喚した体数」の条件を付ける:
  static {affects: {zone: hand, owner: you, filter:
  {types: [creature]}}, if: {cmp: [{turn_count: {kind: summon,
  owner: you, filter: {types: [creature]}}}, "==", 1]},
  mod: {cost_may: {amount: 2, min: 1}}}
- if は支払いのたびに再評価されるため、1体目の支払いでは
  count=0 で不成立、2体目で count=1 で成立し「reduce」選択が
  出る、3体目では count=2 で再び不成立（実測で確認）。
- 「最大で〜してもよい」は cost_may（dmex14-060 の確立形）。

T1705 の実挙動: (1) 1体目（T001）は通常コスト2（reduce は
出ない）。(2) 2体目（T004・コスト3）は reduce が出て1で
召喚できる（タップ合計 2＋1＝3）。(3) 3体目（T002）は
通常コスト2（タップ合計5）。(4) T1705 がいなければ2体目も
通常コスト（タップ合計5）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1705 = {
    "id": "T1705", "name": "ピーチ型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 3, "power": 2000,
    "races": ["スノーフェアリー"],
    "mana": 1,
    "text": ("自分が各ターン2体目に召喚するクリーチャーのコストを"
             "最大2少なくしてもよい。ただし、コストは0以下にはならない。"),
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "if": {"cmp": [
             {"turn_count": {"kind": "summon", "owner": "you",
                             "filter": {"types": ["creature"]}}},
             "==", 1]},
         "mod": {"cost_may": {"amount": 2, "min": 1}}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot723_parse():
    d = find(PROTO, "T1705")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1705
    parsed = parse_card(d, TABLES)
    assert len(parsed.abilities) == 1


def test_pilot723_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1705)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot723_invalid_forms():
    bad = copy.deepcopy(FORM_T1705)
    bad["abilities"][0]["if"]["cmp"][0]["turn_count"]["kind"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1705)
    bad["abilities"][0]["mod"]["cost_may"]["amount"] = "2"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _tapped(e, p=0):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _play_sequence(e, targets):
    """targets の順にプレイを試み、reduce が出たプレイの
    defn リストと最終タップ数を返す。"""
    reduced = []
    current = None
    for _ in range(200):
        bz = _defns(e, "bz", 0)
        if all(t in bz for t in targets):
            return reduced, _tapped(e)
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main":
            nxt = next((t for t in targets
                        if t not in bz and f"play:{t}" in keys), None)
            if nxt is not None:
                current = nxt
                e.answer([keys.index(f"play:{nxt}")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif "reduce" in keys:
            reduced.append(current)
            e.answer([keys.index("reduce")])
        elif kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("全てのプレイが終わらなかった")


def test_pilot723_second_summon_reduced_only(rules):
    """1体目は通常、2体目だけ reduce、3体目は通常。"""
    e = setup(rules,
              {"bz": ["T1705"], "hand": ["T001", "T004", "T002"],
               "mana": ["T001", "T004", "T005", "T001",
                        "T004", "T002", "T005", "T008"]},
              {}, filler="T003", deck_size=20)
    reduced, tapped = _play_sequence(e, ["T001", "T004", "T002"])
    assert reduced == ["T004"]          # 軽減は2体目の T004 だけ
    assert tapped == 2 + 1 + 2          # 2（通常）＋1（3−2）＋2（通常）


def test_pilot723_no_source_no_reduction(rules):
    """T1705 がいなければ2体目も通常コスト。"""
    e = setup(rules,
              {"hand": ["T001", "T004"],
               "mana": ["T001", "T004", "T005", "T001", "T004"]},
              {}, filler="T003", deck_size=20)
    reduced, tapped = _play_sequence(e, ["T001", "T004"])
    assert reduced == []
    assert tapped == 2 + 3
