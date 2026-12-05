# -*- coding: utf-8 -*-
"""第694弾: dm23rp2x-021 バーチカル・ワイバーン —
このクリーチャーが出た時、次の自分のターンのはじめまで、自分が
攻撃される時、相手は自身のパワーが一番小さいクリーチャーを１体
選び、破壊する。

対象: dm23rp2x-021（火 / コスト6 / パワー5000、アーマード・
ワイバーン。by_product 23rp2x.jsonl）。同名別刷り dm23rp2-021。

新語彙なし。最小パワーは selector の extremal: min_power
（第162弾）。攻撃される時は delayed_trigger（when {event: attack,
subject: {owner: opp}, target: player}、duration
until_next_own_turn_start）。相手が自身のクリーチャーを選ぶ
destroy は select に chooser: opponent。

テスト上の注意:
- stp: true の誘発は STP で出た時だけ発火する（core.py:331）。
  通常召喚では不発で、パワー12000以下破壊の決定は出ない。
- マナは火の T1659 を6枚（T001 は自然のため火コストを払えない）。
  6枚とも同一 defn のため pay_mana の組み合わせは1通りで決定は出ず、
  召喚は advance() 内で解決する。
- 相手ターン2の攻撃は T1658 でプレイヤーを攻撃させる。攻撃の
  解決で自分のシールドが1枚ブレイクされる（T001 のため S・トリガー
  なし）。delayed_trigger は attack イベントで発火し、相手が
  自身の最小パワー T1656 を選んで破壊する決定が出る。
- ブロック決定は自分の T1655 に blocker が無いため no_block で答える。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

STP_TRIGGER = {
    "kind": "trigger", "stp": True,
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"], "power_le": 12000},
                    "count": 1}},
    ],
}

MIN_POWER_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "delayed_trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "opp"},
                  "target": "player"},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "extremal": "min_power",
                         "count": 1,
                         "chooser": "opponent"}},
         ],
         "duration": "until_next_own_turn_start"},
    ],
}

FORM_T1655 = {
    "id": "T1655", "name": "バーチカル・ワイバーン型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 5000, "mana": 1,
    "races": ["アーマード・ワイバーン"],
    "keywords": ["s_trigger_plus"],
    "abilities": [copy.deepcopy(STP_TRIGGER),
                  copy.deepcopy(MIN_POWER_TRIGGER)],
    "text": ("{STP} S・トリガー・プラス（このクリーチャーを自分のシールドゾーンから"
             "手札に加える時、コストを支払わずにすぐ召喚してもよい。それが相手の"
             "ターンで、そのターン中に自分のシールドが２つ以上ブレイクされていれば、"
             "このクリーチャーに{x+}能力を与える）\n"
             "{x+}このクリーチャーが出た時、相手のパワー12000以下のクリーチャーを"
             "１体選び、破壊する。\n"
             "このクリーチャーが出た時、次の自分のターンのはじめまで、自分が攻撃"
             "される時、相手は自身のパワーが一番小さいクリーチャーを１体選び、"
             "破壊する。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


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


def test_pilot694_parse():
    d = find(PROTO, "T1655")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1655
    parse_card(d, TABLES)


def test_pilot694_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1655)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot694_invalid_forms():
    bad = copy.deepcopy(FORM_T1655)
    bad["abilities"][1]["effect"][0]["duration"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1655)
    bad2["abilities"][1]["effect"][0]["effect"][0]["select"]["extremal"] = "min_height"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot694_attacked_destroys_own_min_power(rules):
    """相手の攻撃で delayed_trigger が発火し、相手が自身の最小パワー
    T1656 を選んで破壊する。T1657/T1658 は残る。"""
    e = setup(rules,
              {"hand": ["T1655"], "mana": ["T1659"] * 6,
               "shield": ["T001"] * 5},
              {"bz": ["T1656", "T1657", "T1658"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(120):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if "T1656" in _defns(e, "graveyard", 1):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:T1655" in keys:
            e.answer([keys.index("play:T1655")])
        elif kind == "main" and d.get("player") == 1 and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "attack" and "attack:T1658:player" in keys:
            e.answer([keys.index("attack:T1658:player")])
            attacked = True
        elif kind == "choose_cards":
            assert any("T1656" in k for k in keys), f"最小パワーの選択肢が無い: {keys}"
            e.answer([keys.index(next(k for k in keys if "T1656" in k))])
        else:
            _generic(d, keys, e)
    assert attacked is True
    assert "T1656" in _defns(e, "graveyard", 1)
    assert "T1657" in _defns(e, "bz", 1)
    assert "T1658" in _defns(e, "bz", 1)
    assert "T1655" in _defns(e, "bz", 0)
