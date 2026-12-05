# -*- coding: utf-8 -*-
"""第688弾: conditional_play — 破壊された時、墓地から山札の一番下に
置いてもよい。そうした場合、名前に《死神》とある、進化ではない
クリーチャーを１体、自分の墓地からバトルゾーンに出す。

対象: dm39-028 死神人形ベルベル（闇 / コスト3 / パワー2000、
デスパペット）。text は公式行に一致（by_product 39.jsonl）。

新語彙なし。部品はすべて確立済み:
- 破壊誘発: when {event: move, from: bz, to: graveyard,
  reason: destroy, subject: self}（dm14-018 の確立形）。
- 墓地からの自己移動は {ref: self_moved}（第222弾のイディオム。
  誘発の env self は移動前世代のため {ref: self} は不発）。
- 「そうした場合」は move の as: moved＋if {exists: {ref: moved}}
  で受ける（第600弾の if exists 形）。
- 墓地からの出場は move {to: bz, reason: put}（「出す」は move
  reason: put が lint の要求する形）。
- 対象の絞り込みは filter {types: [creature], evolution: false,
  name_has: 死神}（name_has は部分一致）。

テスト上の注意:
- 破壊はバトル敗北で起こす。相手の T010（パワー4000）に先に
  プレイヤー攻撃させてタップさせ、次の自分のターンに T1632
  （パワー2000）で T010 を攻撃して敗北させる（第600弾の _battle
  と同じ段取り）。
- 攻撃決定の key は attack:<攻撃側 defn>:<対象 defn> の形。
- may は kind "yes_no" で来る。yes/no は key 名で選ぶ。
- choose_cards は候補が2枚ある時だけ決定が出る（候補1枚では
  自動適用）。墓地には T1633・T1634 の2枚を置く。
- 山札の一番下は zlist("deck", 0) の末尾で見る。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1632 = {
    "id": "T1632", "name": "死神人形ベルベル型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 3, "power": 2000, "mana": 1,
    "races": ["デスパペット"],
    "text": ("このクリーチャーが破壊された時、墓地から自分の山札の一番下に"
             "置いてもよい。そうした場合、名前に《死神》とある、進化ではない"
             "クリーチャーを１体、自分の墓地からバトルゾーンに出す。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"ref": "self_moved"},
                   "to": "deck", "position": "bottom",
                   "reason": "put", "as": "moved"},
                  {"op": "if",
                   "cond": {"exists": {"ref": "moved"}},
                   "then": [
                       {"op": "choose",
                        "select": {"zone": "graveyard", "owner": "you",
                                   "count": 1,
                                   "filter": {"types": ["creature"],
                                              "evolution": False,
                                              "name_has": "死神"}},
                        "as": "tgt"},
                       {"op": "move",
                        "select": {"ref": "tgt"},
                        "to": "bz", "reason": "put"},
                   ]},
              ]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive(e, plan, stop, limit=1500):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        if stop(e):
            return d
        plan(d, [o["key"] for o in d["options"]])
        if stop(e):
            return d
    raise AssertionError("plan never stopped")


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
        e.answer(list(range(d.get("min", 0))))


def _battle_setup(rules):
    return setup(rules,
                 {"bz": ["T1632"], "graveyard": ["T1633", "T1634"],
                  "shield": ["T001"] * 5},
                 {"bz": ["T010"], "shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def _battle_plan(e, may_answer, pick_defn):
    """T010 に先にプレイヤー攻撃させてタップさせ、次の自分のターンに
    T1632 で T010 を攻撃して敗北させる。may には may_answer
    ("yes"/"no") で答え、choose では pick_defn を選ぶ。"""
    state = {"opp_attacked": False, "attacked": False}

    def plan(d, keys):
        if d["kind"] == "attack" and d.get("player") == 1 \
                and not state["opp_attacked"] \
                and "attack:T010:player" in keys:
            e.answer([keys.index("attack:T010:player")])
            state["opp_attacked"] = True
            return
        if d["kind"] == "attack" and d.get("player") == 0 \
                and state["opp_attacked"] and not state["attacked"] \
                and "attack:T1632:T010" in keys:
            e.answer([keys.index("attack:T1632:T010")])
            state["attacked"] = True
            return
        if d["kind"] == "yes_no" and d.get("player") == 0:
            e.answer([keys.index(may_answer)])
            return
        if d["kind"] == "choose_cards" and d.get("player") == 0:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == pick_defn]
            assert idx, keys
            e.answer(idx)
            return
        _generic(d, keys, e)

    return plan


def test_pilot688_parse():
    d = find(PROTO, "T1632")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1632
    parse_card(d, TABLES)


def test_pilot688_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1632)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot688_invalid_forms():
    bad = copy.deepcopy(FORM_T1632)
    del bad["abilities"][0]["effect"][0]["body"][0]["to"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1632)
    del bad2["abilities"][0]["effect"][0]["body"][1]["then"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot688_destroyed_then_summon_from_graveyard(rules):
    """may に yes: T1632 は山札の一番下へ行き、選んだ T1633 が
    バトルゾーンに出る。選ばなかった T1634 は墓地に残る。"""
    e = _battle_setup(rules)
    _drive(e, _battle_plan(e, "yes", "T1633"),
           lambda e: "T1633" in _defns(e, "bz", 0))
    assert "T1633" in _defns(e, "bz", 0)
    assert "T1634" in _defns(e, "graveyard", 0)
    assert "T1632" not in _defns(e, "graveyard", 0)
    assert _defns(e, "deck", 0)[-1] == "T1632"


def test_pilot688_may_declined_no_summon(rules):
    """may に no: T1632 は墓地に残り、死神は出ない。"""
    e = _battle_setup(rules)
    _drive(e, _battle_plan(e, "no", "T1633"),
           lambda e: e.s.turn >= 4)
    assert "T1632" in _defns(e, "graveyard", 0)
    assert "T1633" in _defns(e, "graveyard", 0)
    assert "T1634" in _defns(e, "graveyard", 0)
    assert "T1633" not in _defns(e, "bz", 0)
