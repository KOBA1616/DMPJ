"""第760弾: no_leave の一般化（バトルゾーン以外を離れない）。

- エンジン変更: events の移動判定で no_leave を見る条件を
  「バトルゾーンから出る時」から「ゾーンを離れる時」へ広げた。
  印は常在型の affects が届くカードにだけ付くため、対象ゾーンは
  affects 側で決まる（従来のバトルゾーンの札の挙動は変わらない）。
- T1745 玄渦型: 相手の墓地のカードすべてに no_leave を与える常在型。
- 実挙動: 相手が T1746（出た時に自分の墓地のクリーチャーを手札に
  戻す）を出しても、墓地のカードは離れず墓地に残る。
- 対照: 玄渦型が居なければ手札に戻る。
"""
import copy
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_DMRP08_014 = {
    "id": "dmrp08-014",
    "name": "封鎖の誓い 玄渦",
    "types": ["creature"],
    "civs": ["light"],
    "cost": 3,
    "power": 3500,
    "races": ["メタリカ"],
    "mana": 1,
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "graveyard", "owner": "opp"},
         "mod": {"no_leave": True}}],
    "source": {"official": "dmrp08-014", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot760_parse(rules):
    parse_card(copy.deepcopy(FORM_DMRP08_014), TABLES)
    parse_card(find(PROTO, "T1745"), TABLES)
    parse_card(find(PROTO, "T1746"), TABLES)


def test_pilot760_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMRP08_014)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot760_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP08_014)
    bad["abilities"][0]["affects"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, with_lock):
    return scenario.build(rules, {
        "p0": {"deck": ["T002"] * 20,
               "bz": ["T1745"] if with_lock else [],
               "shield": ["T002"]},
        "p1": {"deck": ["T002"] * 20, "hand": ["T1746"],
               "mana": ["T003", "T003", "T003"],
               "graveyard": ["T004"], "shield": ["T002"]},
        "seed": 5})


def _drive(e):
    s = e.s
    for _ in range(200):
        d = e.advance()
        if d is None or s.result is not None:
            break
        keys = [o.get("key") for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 1:
            if "play:T1746" in keys:
                e.answer([keys.index("play:T1746")])
                continue
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.turn >= 4:
            break


def _zone(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def test_pilot760_graveyard_locked(rules):
    e = _setup(rules, True)
    _drive(e)
    assert _zone(e, "graveyard", 1) == ["T004"]   # 離れず残る
    assert "T004" not in _zone(e, "hand", 1)      # 手札に戻らない


def test_pilot760_control_unlocked(rules):
    e = _setup(rules, False)
    _drive(e)
    assert _zone(e, "graveyard", 1) == []         # 対照: 戻る
    assert "T004" in _zone(e, "hand", 1)
