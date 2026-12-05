# -*- coding: utf-8 -*-
"""第707弾: mill_as_breaks — このクリーチャーをバトルゾーンに出した時、
自分の山札の上から３枚を墓地に置く。こうして墓地に置いたドラゴン１体に
つき、そのターン、このクリーチャーはシールドをさらに１枚ブレイクする。

対象: dmr16g-028 熱血龍 スリリング・ジェット（火 / コスト6 / パワー5000 /
ガイアール・コマンド・ドラゴン）。text は公式行に一致（by_product r16g.jsonl）。
同名別刷りなし。

新語彙なし。形は既存語彙の組み合わせ:
- CIP 誘発は when {event: move, to: bz, subject: self}（dmx26-054 と同一形）。
- mill {owner: you, count: 3, as: m}（dmx26-054 と同一形）で山札の上から
  ３枚を墓地へ。as: で束縛した山札のカード列は set_var の count で数えられる。
- set_var {name: n, value: {count: {ref: m, filter: {race_has: ドラゴン}}}}
  （dmx26-054 の set_var と同一形。race_has は部分一致のため「ドラゴン」を
  含む種族すべてに当たる）。
- modify {select: {ref: self}, mod: {breaks_add: {var: n}},
  duration: end_of_turn}（dm26ex4-cho021 の第324弾確立形。set_var で数えた
  値を生成時に焼く）。

テスト上の注意:
- 山札の指定順序は逆順でトップになる（scenario.build が指定カードを1枚ずつ
  トップへ移す）。deck: [T598, T001, T532] と書くと上から T532・T001・T598。
- T1689 はスピードアタッカーのため出たターンに攻撃できる。pay_mana は
  組み合わせが1通り（T005×6）のため決定が出ず、召喚は advance() 内で解決する。
- choose_breaker は break_opts が1通りなら出ない（第701弾）。
- ブレイクしたシールドは相手の手札へ行く。相手ターン開始時点の相手手札は
  ブレイク分＋ターン2開始ドロー1枚。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1689 = {
    "id": "T1689", "name": "スリリング・ジェット型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "mana": 1, "power": 5000,
    "races": ["ガイアール・コマンド・ドラゴン"],
    "text": ("スピードアタッカー（このクリーチャーは召喚酔いしない）"
             "このクリーチャーをバトルゾーンに出した時、自分の山札の上から３枚を"
             "墓地に置く。こうして墓地に置いたドラゴン１体につき、そのターン、"
             "このクリーチャーはシールドをさらに１枚ブレイクする。"),
    "keywords": ["speed_attacker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "mill", "owner": "you", "count": 3, "as": "m"},
             {"op": "set_var", "name": "n",
              "value": {"count": {"ref": "m",
                                  "filter": {"race_has": "ドラゴン"}}}},
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"breaks_add": {"var": "n"}},
              "duration": "end_of_turn"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot707_parse():
    d = find(PROTO, "T1689")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1689
    parse_card(d, TABLES)


def test_pilot707_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1689)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot707_invalid_forms():
    bad = copy.deepcopy(FORM_T1689)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1689)
    bad["abilities"][0]["effect"][2]["duration"] = "forever_and_ever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _run_attack(rules, deck, max_steps=400):
    """T1689 をターン1に召喚し、CIP のミルで付いたブレイク増加で相手
    プレイヤーを攻撃する。相手ターン開始で返す。"""
    e = setup(rules,
              {"hand": ["T1689"], "mana": ["T005"] * 6,
               "deck": deck, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            return e, attacked
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main":
            hit = next((i for i, k in enumerate(keys)
                        if k in ("play:T1689", "summon:T1689")), None)
            if hit is not None:
                e.answer([hit])
            else:
                e.answer([keys.index("pass")])
            continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
            continue
        if kind == "attack" and e.s.active == 0:
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:T1689:player")), None)
            if hit is not None:
                e.answer([hit])
                attacked = True
                continue
        if kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "choose_shields":
            e.answer(list(range(d["min"])))
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手ターン開始に到達しなかった")


def test_pilot707_mill_two_dragons_breaks_three(rules):
    """山札の上3枚がドラゴン・非ドラゴン・ドラゴンなら、ミル後に墓地へ
    3枚行き、ブレイクは 1＋2＝3枚になる。"""
    e, attacked = _run_attack(rules, ["T598", "T001", "T532"])
    assert attacked, "攻撃できなかった"
    assert sorted(_defns(e, "graveyard", 0)) == ["T001", "T532", "T598"], \
        _defns(e, "graveyard", 0)
    assert len(e.zlist("deck", 0)) == 20, _defns(e, "deck", 0)
    assert _defns(e, "shield", 1) == ["T001"] * 2, _defns(e, "shield", 1)
    # 相手の手札: ブレイク3枚＋ターン2開始ドロー1枚。
    assert sorted(_defns(e, "hand", 1)) == ["T001"] * 4, _defns(e, "hand", 1)


def test_pilot707_mill_no_dragons_breaks_one(rules):
    """対照: 山札の上3枚がすべて非ドラゴンならブレイクは1枚のまま。"""
    e, attacked = _run_attack(rules, ["T001", "T001", "T001"])
    assert attacked, "攻撃できなかった"
    assert sorted(_defns(e, "graveyard", 0)) == ["T001"] * 3, \
        _defns(e, "graveyard", 0)
    assert len(e.zlist("deck", 0)) == 20, _defns(e, "deck", 0)
    assert _defns(e, "shield", 1) == ["T001"] * 4, _defns(e, "shield", 1)
    # 相手の手札: ブレイク1枚＋ターン2開始ドロー1枚。
    assert sorted(_defns(e, "hand", 1)) == ["T001"] * 2, _defns(e, "hand", 1)
