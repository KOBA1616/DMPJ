"""第762弾: かぼちゃうちゃうちゃう（墓地を離れない＋墓地から呪文を
唱えられない）。

- T1749 かぼちゃ型: partial 済みのマッハファイター（出た時の modify）
  に2つの常在型を足す。墓地のロックは第760弾の no_leave 一般化を
  owner: any で（「カードは墓地を離れない」は両プレイヤー対象）。
  唱え禁止は static {affects: {zone: graveyard, owner: any,
  filter: {types: [spell]}}, mod: {deny: [cast]}}。
- 実挙動: (1) かぼちゃ型が場にあると、相手が自分の墓地のカードを
  戻す効果（T1746）でも墓地のカードは離れない。
  (2) 墓地の呪文への permits(cid, "cast") が False になり、
  T1750（墓地の呪文を唱える出た時効果）でも唱えられない。
- 対照: かぼちゃ型が居なければ戻るし、唱えて2枚引ける。
"""
import copy
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_DMRP20_020 = {
    "id": "dmrp20-020",
    "name": "かぼちゃうちゃうちゃう",
    "types": ["creature"],
    "civs": ["nature"],
    "cost": 3,
    "power": 4000,
    "races": ["グランセクト", "レクスターズ"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                 "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "static",
         "affects": {"zone": "graveyard", "owner": "any"},
         "mod": {"no_leave": True}},
        {"kind": "static",
         "affects": {"zone": "graveyard", "owner": "any",
                     "filter": {"types": ["spell"]}},
         "mod": {"deny": ["cast"]}}],
    "source": {"official": "dmrp20-020", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot762_parse(rules):
    parse_card(copy.deepcopy(FORM_DMRP20_020), TABLES)
    parse_card(find(PROTO, "T1749"), TABLES)
    parse_card(find(PROTO, "T1750"), TABLES)


def test_pilot762_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMRP20_020)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot762_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP20_020)
    bad["abilities"][2]["mod"]["deny"] = ["fly"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, with_lock, p1_hand, p1_graveyard):
    return scenario.build(rules, {
        "p0": {"deck": ["T002"] * 20,
               "bz": ["T1749"] if with_lock else [],
               "shield": ["T002"]},
        "p1": {"deck": ["T002"] * 20, "hand": p1_hand,
               "mana": ["T003", "T003", "T003"],
               "graveyard": p1_graveyard, "shield": ["T002"]},
        "seed": 5})


def _drive_play(e, defn):
    s = e.s
    played = False
    for _ in range(200):
        d = e.advance()
        if d is None or s.result is not None:
            break
        keys = [o.get("key") for o in d["options"]]
        if played and d["player"] == 1 and d["kind"] in ("main", "attack"):
            break   # 出た時効果まで解決し、次の判断に戻ったところで止める
        if d["kind"] == "main" and d["player"] == 1:
            if f"play:{defn}" in keys:
                played = True
                e.answer([keys.index(f"play:{defn}")])
                continue
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes") if "yes" in keys else 0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.turn >= 4:
            break


def _zone(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def test_pilot762_graveyard_locked_any(rules):
    e = _setup(rules, True, ["T1746"], ["T004"])
    _drive_play(e, "T1746")
    assert _zone(e, "graveyard", 1) == ["T004"]   # 自分の墓地でも離れない
    assert "T004" not in _zone(e, "hand", 1)


def test_pilot762_cast_from_graveyard_denied(rules):
    e = _setup(rules, True, ["T1750"], ["T003"])
    cid = next(c for c in e.s.zones["graveyard"][1]
               if e.s.cards[c].defn == "T003")
    assert e.permits(cid, "cast") is False        # 唱える許可が無い
    hand_before = len(_zone(e, "hand", 1))
    _drive_play(e, "T1750")
    # ターン開始のドロー2回分 (+2) と出した分 (-1) だけが残り、
    # 呪文のドローは起きない
    assert len(_zone(e, "hand", 1)) == hand_before + 1
    assert _zone(e, "graveyard", 1) == ["T003"]


def test_pilot762_control_cast_allowed(rules):
    e = _setup(rules, False, ["T1750"], ["T003"])
    cid = next(c for c in e.s.zones["graveyard"][1]
               if e.s.cards[c].defn == "T003")
    assert e.permits(cid, "cast") is True
    hand_before = len(_zone(e, "hand", 1))
    _drive_play(e, "T1750")
    # ターン開始のドロー2回分 (+2) と出した分 (-1) に加えて、
    # T003 を唱えて2枚引く (+2)。唱え禁止のケースとの差は2枚
    assert len(_zone(e, "hand", 1)) == hand_before + 3
