"""第761弾: mana_zone_lock（相手のマナゾーンのカードは離れない）。

- 第760弾で一般化した no_leave をマナゾーンに使う。
  T1747 シェルフォ型: static {affects: {zone: mana, owner: opp},
  mod: {no_leave: true}} ＋ partial 済みのササゲール（sac_reduce）。
- 実挙動: シェルフォ型が場にあると、相手のマナを墓地に置く効果
  （T1748 の出た時効果）でも相手のマナは離れない。
- 対照: シェルフォ型が居なければ相手のマナは墓地に行く。
  なお、マナをタップして支払うのは「離れる」ではないので妨げない。
"""
import copy
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_DMRP18_050 = {
    "id": "dmrp18-050",
    "name": "群蟲 シェルフォ-２",
    "types": ["creature"],
    "civs": ["nature"],
    "cost": 3,
    "power": 3000,
    "races": ["コロニー・ビートル", "ディスタス"],
    "mana": 1,
    "abilities": [
        {"kind": "static", "affects": "self", "mod": {"sac_reduce": 2}},
        {"kind": "static",
         "affects": {"zone": "mana", "owner": "opp"},
         "mod": {"no_leave": True}}],
    "source": {"official": "dmrp18-050", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot761_parse(rules):
    parse_card(copy.deepcopy(FORM_DMRP18_050), TABLES)
    parse_card(find(PROTO, "T1747"), TABLES)
    parse_card(find(PROTO, "T1748"), TABLES)


def test_pilot761_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMRP18_050)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot761_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP18_050)
    bad["abilities"][1]["mod"]["no_leave"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, with_lock):
    return scenario.build(rules, {
        "p0": {"deck": ["T002"] * 20, "hand": ["T1748"],
               "mana": ["T008", "T008", "T008"],
               "bz": ["T1747"] if with_lock else [],
               "shield": ["T002"]},
        "p1": {"deck": ["T002"] * 20, "mana": ["T001", "T002"],
               "shield": ["T002"]},
        "seed": 5})


def _drive(e):
    s = e.s
    for _ in range(200):
        d = e.advance()
        if d is None or s.result is not None:
            break
        keys = [o.get("key") for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            if "play:T1748" in keys:
                e.answer([keys.index("play:T1748")])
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


def test_pilot761_mana_locked(rules):
    e = _setup(rules, True)
    _drive(e)
    assert sorted(_zone(e, "mana", 1)) == ["T001", "T002"]  # 離れない
    assert _zone(e, "graveyard", 1) == []


def test_pilot761_control_unlocked(rules):
    e = _setup(rules, False)
    _drive(e)
    assert len(_zone(e, "mana", 1)) == 1      # 対照: 1枚墓地に行く
    assert len(_zone(e, "graveyard", 1)) == 1
