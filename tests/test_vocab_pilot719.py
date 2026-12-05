# -*- coding: utf-8 -*-
"""第719弾: shield_cycle（TOYザマス型）

対象: T1701 TOYザマス型（ゼロ、コスト4、パワー3000、ジョーカーズ）。
「このクリーチャーがバトルゾーンに出た時、相手のシールドを１つ選ぶ。
相手はそれを自身の山札の一番下に置く。その後、相手は自身の山札の
上から１枚目を裏向きのまま、新しいシールドとしてシールドゾーンに
置く。相手がカードをシールドゾーンに置く時、自分はカードを１枚
引いてもよい。」

形: 新語彙なし（既存語彙の組み合わせ）。
- CIP: choose {select: {zone: shield, owner: opp, count: 1}, as: s}
  （「見る」とは書かれていないため look は付けない。選択肢の key は
  すべて "shield" で区別できないため、テストでは option の cid から
  defn を見て選ぶ。第718弾と同一）＋ move {select: {ref: s, zone:
  shield}, to: deck, position: bottom, reason: put} ＋ move {select:
  {zone: deck, owner: opp, from_top: 1}, to: shield, reason: charge}
  （シールド化の確立形。第714弾と同一）。
- シールド置き誘発: trigger when {event: move, to: shield, subject:
  {owner: opp}}（第714弾の dm24ex3-004 と同一形。converted に同形
  42件）＋ may ＋ draw {player: you, count: 1}。CIP 自身のシールド化
  でも発火する（文面どおり）。

T1701 の実挙動: (1) T1701 を召喚すると CIP で相手のシールドから
T008 を選び、山札の一番下へ置いた後、山札の上から T001 を新しい
シールドとして置き、シールド置き誘発で1枚引く（相手のシールドは
5枚のまま、山札は20枚のまま、一番下が T008 になる）。(2) 相手の
シールドが0枚でも CIP は進み、山札の上から1枚が新しいシールドに
なり、誘発で1枚引く。(3) may に no と答えると引かない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1701 = {
    "id": "T1701", "name": "TOYザマス型",
    "types": ["creature"], "civs": ["zero"],
    "cost": 4, "power": 3000, "races": ["ジョーカーズ"],
    "mana": 1,
    "text": ("このクリーチャーがバトルゾーンに出た時、相手のシールドを１つ選ぶ。"
             "相手はそれを自身の山札の一番下に置く。その後、相手は自身の山札の"
             "上から１枚目を裏向きのまま、新しいシールドとしてシールドゾーンに"
             "置く。相手がカードをシールドゾーンに置く時、自分はカードを１枚"
             "引いてもよい。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "shield", "owner": "opp", "count": 1},
              "as": "s"},
             {"op": "move",
              "select": {"ref": "s", "zone": "shield"},
              "to": "deck", "position": "bottom", "reason": "put"},
             {"op": "move",
              "select": {"zone": "deck", "owner": "opp", "from_top": 1},
              "to": "shield", "reason": "charge"},
         ]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "shield",
                  "subject": {"owner": "opp"}},
         "effect": [
             {"op": "may",
              "body": [{"op": "draw", "player": "you", "count": 1}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot719_parse():
    d = find(PROTO, "T1701")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1701
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"]
    assert len(parsed.abilities) == 2
    assert parsed.abilities[0]["kind"] == "trigger"
    assert parsed.abilities[1]["kind"] == "trigger"


def test_pilot719_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1701)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot719_invalid_forms():
    bad = copy.deepcopy(FORM_T1701)
    del bad["abilities"][0]["effect"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1701)
    bad["abilities"][0]["effect"][1]["position"] = "middle"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1701)
    bad["abilities"][1]["effect"][0]["body"][0]["count"] = "one"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player))


def _run(rules, shields, may_yes=True, max_steps=400):
    """T1701 を手札から召喚する。マナはゼロ文明の T423 を4枚。
    先手のターン1にはドローが無いため、手札は召喚後に空になる。
    CIP 解決後の自分の攻撃決定で止めて返す。"""
    e = setup(rules,
              {"hand": ["T1701"], "mana": ["T423"] * 4},
              {"shield": shields},
              filler="T001", deck_size=20)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            return e
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if "play:T1701" in keys:
                e.answer([keys.index("play:T1701")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes" if may_yes else "no")])
        elif kind == "choose_cards":
            # シールドの選択肢は key がすべて "shield" のため、
            # option の cid から defn を見て T008 を選ぶ
            idx = next(i for i, o in enumerate(d["options"])
                       if e.s.cards[o["cid"]].defn == "T008")
            e.answer([idx])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止点に到達しなかった")


def test_pilot719_shield_cycle_and_draw(rules):
    """CIP で相手の T008 シールドが山札の一番下へ行き、山札の上から
    T001 が新しいシールドになり、誘発で1枚引く。停止点は自分の
    ターン2の攻撃決定のため、自分のターン開始ドロー（＋1枚）と相手
    のターン開始ドロー（山札−1枚）が混ざる点に注意。"""
    e = _run(rules, ["T008", "T001", "T001", "T001", "T001"])
    assert _defns(e, "shield", 1) == ["T001"] * 5
    assert len(e.s.zones["deck"][1]) == 19
    assert e.s.cards[e.s.zones["deck"][1][-1]].defn == "T008"
    assert _defns(e, "hand", 0) == ["T001", "T001"]


def test_pilot719_no_shields_still_cycles(rules):
    """相手のシールドが0枚でも CIP は進み、山札の上から1枚が新しい
    シールドになり、誘発で1枚引く（停止点のターン開始ドロー分を
    見込む）。"""
    e = _run(rules, [])
    assert _defns(e, "shield", 1) == ["T001"]
    assert len(e.s.zones["deck"][1]) == 18
    assert _defns(e, "hand", 0) == ["T001", "T001"]


def test_pilot719_may_decline_no_draw(rules):
    """may に no と答えると、循環は起きるが引かない（手札の1枚は
    停止点までのターン開始ドロー）。"""
    e = _run(rules, ["T008", "T001", "T001", "T001", "T001"],
             may_yes=False)
    assert _defns(e, "shield", 1) == ["T001"] * 5
    assert e.s.cards[e.s.zones["deck"][1][-1]].defn == "T008"
    assert _defns(e, "hand", 0) == ["T001"]
