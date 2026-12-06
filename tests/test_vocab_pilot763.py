"""第763弾: テルス・ルース（自分のマナが相手によって墓地に置かれる時、
かわりにとどまる置換）。

- T1751 テルス型: replace {when: {event: move, from: mana,
  to: graveyard, by: opp, subject: {owner: you}}, instead: []}。
  置換の発生源はバトルゾーンのこのクリーチャーで、対象は自分の
  マナゾーンのカード全般。instead: [] が「とどまる」（ミハイル型の
  置換と同じ形）。by: opp で「相手によって」を絞る。
- 実挙動: (1) 相手の T1748（出た時に相手のマナを墓地に置く）でも
  自分のマナはとどまる。(2) 自分の効果（T1752）で自分のマナを
  墓地に置く時は置換されず墓地に行く。
- 対照: テルス型が居なければ相手の効果でマナは墓地に行く。
"""
import copy
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_DMX11_068 = {
    "id": "dmx11-068",
    "name": "光波の守護者テルス・ルース",
    "types": ["creature"],
    "civs": ["light"],
    "cost": 2,
    "power": 2500,
    "races": ["ガーディアン"],
    "mana": 1,
    "keywords": ["blocker", "cannot_attack_player"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "from": "mana", "to": "graveyard",
                  "by": "opp", "subject": {"owner": "you"}},
         "instead": []}],
    "source": {"official": "dmx11-068", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot763_parse(rules):
    parse_card(copy.deepcopy(FORM_DMX11_068), TABLES)
    parse_card(find(PROTO, "T1751"), TABLES)
    parse_card(find(PROTO, "T1752"), TABLES)


def test_pilot763_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMX11_068)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot763_invalid_forms():
    bad = copy.deepcopy(FORM_DMX11_068)
    bad["abilities"][0]["when"]["by"] = "anyone"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, with_lock, p0_hand, p1_hand):
    return scenario.build(rules, {
        "p0": {"deck": ["T002"] * 20, "hand": p0_hand,
               "mana": ["T001", "T002", "T008", "T008", "T008"],
               "bz": ["T1751"] if with_lock else [],
               "shield": ["T002"]},
        "p1": {"deck": ["T002"] * 20, "hand": p1_hand,
               "mana": ["T008", "T008", "T008"],
               "shield": ["T002"]},
        "seed": 5})


def _drive_play(e, player, defn):
    s = e.s
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            break
        keys = [o.get("key") for o in d["options"]]
        if d["kind"] == "main" and d["player"] == player:
            if f"play:{defn}" in keys:
                e.answer([keys.index(f"play:{defn}")])
                continue
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_replacement":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.turn >= 5:
            break


def _zone(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def test_pilot763_opp_mana_break_stays(rules):
    e = _setup(rules, True, [], ["T1748"])
    _drive_play(e, 1, "T1748")
    assert sorted(_zone(e, "mana", 0)) == \
        ["T001", "T002", "T008", "T008", "T008"]   # とどまる
    assert _zone(e, "graveyard", 0) == []


def test_pilot763_control_mana_break_works(rules):
    e = _setup(rules, False, [], ["T1748"])
    _drive_play(e, 1, "T1748")
    assert len(_zone(e, "mana", 0)) == 4          # 対照: 1枚落ちる
    assert len(_zone(e, "graveyard", 0)) == 1


def test_pilot763_own_mana_break_not_replaced(rules):
    e = _setup(rules, True, ["T1752"], [])
    _drive_play(e, 0, "T1752")
    assert len(_zone(e, "mana", 0)) == 4          # 自分の効果では置換されない
    assert len(_zone(e, "graveyard", 0)) == 1
