# -*- coding: utf-8 -*-
"""第722弾: ignore_abilities_this_turn（アルカディアス型）

対象: T1704 アルカディアス型（光/闇、進化クリーチャー、コスト8、
パワー12500、エンジェル・コマンド／ロスト・クルセイダー、
T・ブレイカー）。実カードは dm22ex2-007 闇鎧亜グランド・
アルカディアス。

形: 新語彙なし（既存語彙の組み合わせ）。「そのターン、その
クリーチャーの能力を無視する」は mod: {ignore: [all]} の
modify（ドキンダムX GS dmsp02-011 の確立形）で表せる。
- 唱えられない: static {if: {is_turn: you}, affects: {zone: hand,
  owner: opp, filter: {types: [spell]}}, mod: {deny: [cast]}}
  （dm26ex4-019 と同形）。
- 能力無視: 攻撃時誘発と相手ターン開始時誘発（when
  {event: turn_start} ＋ if {is_turn: opp}）の2本に
  may → modify {select: 相手1体, mod: {ignore: [all]},
  duration: end_of_turn}。
- スレイヤー付与: static {affects: {zone: bz, owner: you,
  other: true, filter: {race_has: コマンド}}, mod:
  {grant: [slayer]}}。

T1704 の実挙動: (1) 自分の他のコマンド（シャッフ）にスレイヤー
が付き、自身には付かない。(2) 攻撃時誘発で T004 を選ぶと、
T004 のブロック可否（permits）が True から False になる
（chars の keywords 表示は残るが、無視は permits 側に効く）。
(3) 自分のターン中、相手の手札の呪文は唱えられない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

_MAY_IGNORE = {
    "kind": "trigger",
    "effect": [
        {"op": "may",
         "body": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1},
              "mod": {"ignore": ["all"]},
              "duration": "end_of_turn"},
         ]},
    ],
}

FORM_T1704 = {
    "id": "T1704", "name": "アルカディアス型",
    "types": ["creature", "evolution"], "civs": ["light", "darkness"],
    "cost": 8, "power": 12500,
    "races": ["エンジェル・コマンド", "ロスト・クルセイダー"],
    "mana": 1,
    "evolve_from": {"races": ["エンジェル・コマンド"]},
    "keywords": ["triple_breaker"],
    "text": ("進化：エンジェル・コマンド１体の上に置く。T・ブレイカー。"
             "自分のターン中、相手は呪文を唱えられない。"
             "このクリーチャーが攻撃する時、または、相手のターンのはじめに、"
             "相手のクリーチャーを１体選んでもよい。そうしたら、そのターン、"
             "そのクリーチャーの能力を無視する。"
             "自分の他のコマンドすべてに「スレイヤー」を与える。"),
    "abilities": [
        {"kind": "static",
         "if": {"is_turn": "you"},
         "affects": {"zone": "hand", "owner": "opp",
                     "filter": {"types": ["spell"]}},
         "mod": {"deny": ["cast"]}},
        dict(_MAY_IGNORE,
             when={"event": "attack", "subject": "self"}),
        dict(_MAY_IGNORE,
             when={"event": "turn_start"}, **{"if": {"is_turn": "opp"}}),
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you", "other": True,
                     "filter": {"race_has": "コマンド"}},
         "mod": {"grant": ["slayer"]}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot722_parse():
    d = find(PROTO, "T1704")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1704
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature", "evolution"]
    # triple_breaker の static 展開分を含む
    assert len(parsed.abilities) == 5


def test_pilot722_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1704)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot722_invalid_forms():
    bad = copy.deepcopy(FORM_T1704)
    bad["abilities"][1]["effect"][0]["body"][0]["mod"]["ignore"] = ["bogus"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1704)
    bad["abilities"][1]["effect"][0]["body"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1704)
    del bad["evolve_from"]
    bad["types"] = ["creature", "evolution"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _cid(e, defn):
    return next(i for i, c in enumerate(e.s.cards) if c.defn == defn)


def test_pilot722_slayer_grant_to_other_commands(rules):
    """自分の他のコマンドにスレイヤーが付き、自身には付かない。"""
    e = setup(rules, {"bz": ["T1704", "dm26rp2-tr008"]}, {},
              filler="T001", deck_size=20)
    assert "slayer" in e.chars(_cid(e, "dm26rp2-tr008"))["keywords"]
    assert "slayer" not in e.chars(_cid(e, "T1704"))["keywords"]


def test_pilot722_opp_cannot_cast_during_my_turn(rules):
    """自分のターン中、相手の手札の呪文は唱えられない。"""
    e = setup(rules, {"bz": ["T1704"]}, {"hand": ["T003"]},
              filler="T001", deck_size=20)
    assert e.permits(_cid(e, "T003"), "cast") is False


def test_pilot722_attack_trigger_ignores_target(rules):
    """攻撃時誘発で相手の T004 を選ぶと、ブロック可否が
    True から False になる（能力が無視される）。"""
    e = setup(rules, {"bz": ["T1704"]}, {"bz": ["T004"]},
              filler="T001", deck_size=20)
    t4 = _cid(e, "T004")
    assert e.permits(t4, "block") is True
    stage = 0
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0 and stage == 0:
            e.answer([keys.index("attack:T1704:player")])
            stage = 1
        elif kind == "yes_no" and stage == 1:
            e.answer([keys.index("yes")])
            stage = 2
        elif stage == 2:
            assert e.permits(t4, "block") is False
            return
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
    raise AssertionError("誘発の解決に到達しなかった")
