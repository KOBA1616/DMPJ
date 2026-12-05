# -*- coding: utf-8 -*-
"""第702弾: evolution_base（進化元であったカードを墓地からバトルゾーンに出す、pure 1件）

対象: T1684 大作家シバ型（自然、コスト4、パワー6000、ドリームメイト進化、
W・ブレイカー）。
「このクリーチャーが破壊された時、このクリーチャーの進化元であったカードを
１枚、墓地からバトルゾーンに出してもよい。」

形: 新語彙なし。第294弾の event.was_under 参照（離れる時に下にあった
カードすべて）を choose の select に使い、zone: graveyard で「墓地から」
に絞る。破壊の誘発は when {event: move, from: bz, to: graveyard,
reason: destroy, subject: self}（dmex12-004 と同一形）。「〜してもよい」
は op: may（yes_no 決定、yes=0 / no=1）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TRIGGER = {
    "kind": "trigger",
    "when": {
        "event": "move",
        "from": "bz",
        "to": "graveyard",
        "reason": "destroy",
        "subject": "self",
    },
    "effect": [
        {"op": "may",
         "body": [
             {"op": "choose",
              "select": {"ref": "event.was_under", "zone": "graveyard",
                         "count": 1},
              "as": "base"},
             {"op": "move",
              "select": {"ref": "base"},
              "to": "bz",
              "reason": "put"},
         ]},
    ],
}

FORM_T1684 = {
    "id": "T1684", "name": "大作家シバ型",
    "types": ["creature", "evolution"], "civs": ["nature"],
    "cost": 4, "mana": 1, "power": 6000,
    "races": ["ドリームメイト"],
    "keywords": ["double_breaker"],
    "evolve_from": {"races": ["ドリームメイト"]},
    "abilities": [copy.deepcopy(TRIGGER)],
    "text": ("進化-自分のドリームメイト１体の上に置く。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)\n"
             "このクリーチャーが破壊された時、このクリーチャーの進化元であった"
             "カードを１枚、墓地からバトルゾーンに出してもよい。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot702_parse():
    d = find(PROTO, "T1684")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1684
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature", "evolution"]
    assert parsed.evolve_from == {"races": ["ドリームメイト"]}
    # double_breaker のキーワード展開で static が先頭に追加されるため2件
    assert len(parsed.abilities) == 2
    assert parsed.abilities[1]["kind"] == "trigger"


def test_pilot702_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1684)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot702_invalid_forms():
    bad = copy.deepcopy(FORM_T1684)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1684)
    bad["abilities"][0]["when"]["top"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _run(rules, answer_may, max_steps=400, card_id="T1684"):
    """T613（ドリームメイト）の上に T1684 を進化で出し、ターン1に
    プレイヤーへ攻撃してタップさせる。ターン2に相手の T1045（パワー7000）
    が T1684（パワー6000）に攻撃してバトルで破壊する。破壊誘発の may に
    答え、自分のターン2の charge 決定時点で状態を返す。
    card_id で実カード（dm32-065）の挙動も同じドライバで回せる。"""
    e = setup(rules,
              {"bz": ["T613"], "hand": [card_id], "mana": ["T001"] * 4,
               "shield": ["T001"] * 5},
              {"bz": ["T1045"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    t1684 = next(i for i, c in enumerate(e.s.cards) if c.defn == card_id)
    t613 = next(i for i, c in enumerate(e.s.cards) if c.defn == "T613")
    t1045 = next(i for i, c in enumerate(e.s.cards) if c.defn == "T1045")
    attacked = {"done": False}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn >= 3:
            return e, t1684, t613, t1045
        if kind == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "main" and d.get("player") == 0:
            if f"play:{card_id}" in keys:
                e.answer([keys.index(f"play:{card_id}")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "choose_evo_source":
            e.answer([0])
        elif kind == "attack" and d.get("player") == 0 \
                and f"attack:{card_id}:player" in keys and not attacked["done"]:
            e.answer([keys.index(f"attack:{card_id}:player")])
            attacked["done"] = True
        elif kind == "attack" and d.get("player") == 1 \
                and f"attack:T1045:{card_id}" in keys:
            e.answer([keys.index(f"attack:T1045:{card_id}")])
        elif kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0 if answer_may else 1])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("破壊誘発の解決に到達しなかった")


def test_pilot702_may_yes_returns_base(rules):
    """may で yes: 進化元 T613 が墓地からバトルゾーンに出る。"""
    e, t1684, t613, t1045 = _run(rules, True)
    assert e.s.cards[t1684].zone == "graveyard", "T1684 が墓地にない"
    assert e.s.cards[t613].zone == "bz", "進化元 T613 がバトルゾーンに出ていない"
    assert e.s.cards[t613].under == [], "出た T613 の下にカードが残っている"
    assert e.s.cards[t1045].zone == "bz", "攻撃した T1045 が場に残っていない"
    assert "T1684" in _defns(e, "graveyard", 0)


def test_pilot702_may_no_keeps_base_in_graveyard(rules):
    """may で no: 進化元 T613 は墓地に残る。"""
    e, t1684, t613, t1045 = _run(rules, False)
    assert e.s.cards[t1684].zone == "graveyard", "T1684 が墓地にない"
    assert e.s.cards[t613].zone == "graveyard", "進化元 T613 が墓地に残っていない"
    assert "T613" in _defns(e, "graveyard", 0)
    assert e.s.cards[t1045].zone == "bz"
