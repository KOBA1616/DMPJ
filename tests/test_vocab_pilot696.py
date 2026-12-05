# -*- coding: utf-8 -*-
"""第696弾: under_count_reached_trigger（dm22ex1-cho17 禁断のモモキングダム型）

対象: T1663 禁断のモモキングダム型（闇/火、コスト4、パワー9999、スター進化、
レクスターズ/禁断/ジョーカーズ、W・ブレイカー）。
第3能力（新規）: このクリーチャーに含まれるカードが4枚になった時（下が3枚の時）、
相手のコスト9以下のクリーチャーを1体破壊する。
形: when {event: evolve_base, top: self} + if {cmp: [{count: {under_of: self}}, ==, 3]}
+ destroy {select: {zone: bz, owner: opp, filter: {types: [creature], cost_le: 9}, count: 1}}。
新語彙なし（evolve_base＋top: self＋under_of＋cost_le は既存）。
第1能力（他のレクスターズが出た時、山札の上から1枚を自分の下に置いてもよい）と
第2能力（カードが4枚以上含まれていなければ攻撃できず相手に選ばれない）は
partial の既存能力をそのまま載せる。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

PUT_UNDER_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz",
             "subject": {"owner": "you", "other": True,
                         "filter": {"race_has": "レクスターズ"}}},
    "effect": [
        {"op": "may",
         "body": [
             {"op": "put_under",
              "select": {"zone": "deck", "owner": "you",
                         "count": 1, "from_top": 1},
              "onto": {"ref": "self"}},
         ]},
    ],
}

LOCK_STATIC = {
    "kind": "static",
    "affects": "self",
    "mod": {"deny": ["attack_player", "attack_creature", "be_chosen"]},
    "if": {"not": {"cmp": [{"count": {"under_of": "self"}}, ">=", 3]}},
}

DESTROY_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "evolve_base", "top": "self"},
    "if": {"cmp": [{"count": {"under_of": "self"}}, "==", 3]},
    "effect": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"], "cost_le": 9},
                    "count": 1}},
    ],
}

FORM_T1663 = {
    "id": "T1663", "name": "禁断のモモキングダム型",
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


def _momokido(e):
    for c in e.zlist("bz", 0):
        if e.s.cards[c].defn == "T1663":
            return c
    return None


def _generic(d, keys, e):
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "block" and "no_block" in keys:
        e.answer([keys.index("no_block")])
    elif d["kind"] == "choose_breaker":
        e.answer([max(range(len(keys)),
                  key=lambda i: int(keys[i].split(":")[1]))])
    elif d["kind"] == "choose_shields":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def _run(rules, entries, stop):
    """T1663 をスター進化で出し、T1664 を entries 回出す。stop(e, d) が真に
    なったら (engine, モモキングダムの cid) を返す。"""
    e = setup(rules,
              {"hand": ["T1663", "T1664", "T1664"],
               "mana": ["T1667"] * 6 + ["T1668"] * 3,
               "bz": ["T1664"], "shield": ["T001"] * 5},
              {"bz": ["T1665", "T1666"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = 0
    for _ in range(120):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            hand = _defns(e, "hand", 0)
            if "T1663" in hand:
                e.answer([keys.index("play:T1663")])
            elif played < entries and "T1664" in hand:
                e.answer([keys.index("play:T1664")])
                played += 1
            else:
                e.answer([keys.index("pass")])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            tgt = [k for k in keys if "T1665" in k]
            assert tgt, f"破壊の選択肢に T1665 が無い: {keys}"
            assert not [k for k in keys if "T1666" in k], \
                f"破壊の選択肢にコスト10の T1666 が混ざっている: {keys}"
            e.answer([keys.index(tgt[0])])
        elif kind == "attack" and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
        m = _momokido(e)
        if stop(e, m, d):
            return e, m
    raise AssertionError("停止条件に到達しなかった")


def test_pilot696_parse():
    d = find(PROTO, "T1663")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1663
    parse_card(d, TABLES)


def test_pilot696_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1663)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot696_invalid_forms():
    bad = copy.deepcopy(FORM_T1663)
    bad["abilities"][2]["if"]["cmp"][1] = "??"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1663)
    bad2["abilities"][2]["effect"][0]["select"]["filter"]["cost_le"] = "nine"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot696_trigger_fires_at_under_3(rules):
    """下が3枚（合計4枚）になった時、相手のコスト9以下のクリーチャーが破壊される。"""
    e, m = _run(rules, 2,
                lambda e, m, d: "T1665" in _defns(e, "graveyard", 1))
    assert m is not None
    assert len(e.s.cards[m].under) == 3
    assert "T1665" not in _defns(e, "bz", 1)
    assert "T1666" in _defns(e, "bz", 1)


def test_pilot696_trigger_does_not_fire_at_under_2(rules):
    """下が2枚（合計3枚）の時は破壊誘発が起きない。"""
    e, m = _run(rules, 1,
                lambda e, m, d: m is not None
                and len(e.s.cards[m].under) == 2
                and d["kind"] == "main" and d.get("player") == 0)
    assert m is not None
    assert len(e.s.cards[m].under) == 2
    assert "T1665" in _defns(e, "bz", 1)
    assert "T1666" in _defns(e, "bz", 1)
