"""第758弾: majibomber の第2能力（出したクリーチャーと相手の
クリーチャーをバトルさせる）をマジボンバーの誘発の内側に畳む。

- T1743 スプレー型: マジボンバー3の move に as: put_one を付け、
  if {exists: {ref: put_one}} の中で may により相手のクリーチャーを
  選び force_battle でバトルさせる。本文では独立した誘発だが、
  「マジボンバー能力を使って出した時」に限定される点は畳んだ形が
  そのまま保証する。
- 実挙動: 山札の上の T001（パワー2000）を出し、相手の T002
  （パワー1000）とバトルさせて T002 が破壊される。
- 対照: バトルを断ると両方残る。マジボンバーを使わないと
  バトルの選択自体が出ない。
"""
import copy
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": "self"},
    "effect": [
        {"op": "may",
         "body": [
             {"op": "move",
              "select": {"zone": ["hand", "deck"], "from_top": 1,
                         "owner": "you",
                         "filter": {"types": ["creature"],
                                    "not_types": ["evolution"],
                                    "cost_le": 3},
                         "count": 1},
              "to": "bz", "reason": "put", "as": "put_one"},
             {"op": "if",
              "cond": {"exists": {"ref": "put_one"}},
              "then": [
                  {"op": "may",
                   "body": [
                       {"op": "choose",
                        "select": {"zone": "bz", "owner": "opp",
                                   "filter": {"types": ["creature"]},
                                   "count": 1},
                        "as": "foe"},
                       {"op": "force_battle",
                        "a": {"ref": "put_one"},
                        "b": {"ref": "foe"}}]}]}]}]}

FORM_DMRP14_020 = {
    "id": "dmrp14-020",
    "name": "砕砕-スプレー",
    "types": ["creature"],
    "civs": ["fire"],
    "cost": 5,
    "power": 4000,
    "races": ["アーマード・ワイバーン", "チームボンバー"],
    "mana": 1,
    "abilities": [_TRIGGER],
    "source": {"official": "dmrp14-020", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot758_parse(rules):
    parse_card(copy.deepcopy(FORM_DMRP14_020), TABLES)
    parse_card(find(PROTO, "T1743"), TABLES)


def test_pilot758_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMRP14_020)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot758_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP14_020)
    bad["abilities"][0]["effect"][0]["body"][1]["then"][0]["body"][1] \
        ["a"] = {"zone": "moon", "count": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules):
    return scenario.build(rules, {
        "p0": {"deck": ["T002", "T002", "T001"], "hand": ["T1743"],
               "mana": ["T1345", "T1345", "T1345", "T001", "T001"],
               "shield": ["T002"]},
        "p1": {"deck": ["T002"] * 20, "bz": ["T002"],
               "shield": ["T002", "T002"]},
        "seed": 5})


def _bz_tops(e, p):
    # バトルゾーンは共有ゾーン（zones["bz"][0] に両プレイヤーのカードが
    # 並ぶ）ので owner で絞る。墓地はプレイヤーごと（zones["graveyard"][p]）
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p and e.s.cards[c].top_of < 0]


def _gy(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["graveyard"][p]]


def _drive(e, may_script):
    """T1743 を召喚し、次の自分のターンに攻撃して処理する。"""
    s = e.s
    script = list(may_script)
    played = False
    attacked = False
    for _ in range(600):
        d = e.advance()
        if d is None or s.result is not None:
            break
        keys = [o.get("key") for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played:
            if "play:T1743" in keys:
                played = True
                e.answer([keys.index("play:T1743")])
                continue
        if d["kind"] == "attack" and d["player"] == 0 and played:
            if "attack:T1743:player" in keys:
                attacked = True
                e.answer([keys.index("attack:T1743:player")])
                continue
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "yes_no":
            ans = script.pop(0) if script else "no"
            e.answer([keys.index(ans) if ans in keys else 0])
        elif d["kind"] == "choose_cards":
            idxs = []
            for j, o in enumerate(d["options"]):
                c = s.cards[o["cid"]] if "cid" in o else None
                if (c is not None and len(idxs) < d["max"]
                        and ((c.defn == "T001" and c.owner == 0)
                             or (c.defn == "T002" and c.owner == 1))):
                    idxs.append(j)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and s.turn >= 4:
            break
    return attacked


def test_pilot758_majibomber_battle(rules):
    e = _setup(rules)
    attacked = _drive(e, ["yes", "yes"])
    assert attacked
    assert "T001" in _bz_tops(e, 0)        # マジボンバーで出た
    assert "T002" not in _bz_tops(e, 1)    # バトルで破壊された
    assert "T002" in _gy(e, 1)


def test_pilot758_battle_decline(rules):
    e = _setup(rules)
    attacked = _drive(e, ["yes", "no"])
    assert attacked
    assert "T001" in _bz_tops(e, 0)        # 出す方は使った
    assert "T002" in _bz_tops(e, 1)        # バトルは断ったので残る


def test_pilot758_majibomber_decline(rules):
    e = _setup(rules)
    attacked = _drive(e, ["no"])
    assert attacked
    assert "T001" not in _bz_tops(e, 0)    # 出さない
    assert "T002" in _bz_tops(e, 1)        # バトルも起きない
