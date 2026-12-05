# -*- coding: utf-8 -*-
"""第714弾: shield_refresh — このクリーチャーがバトルゾーンに出た時、
プレイヤーをひとり選ぶ。そのプレイヤーは自身のシールドの数を数え、
それを山札に加えてシャッフルし、その後、山札の上から同じ数のカード
を裏向きのまま、シールドゾーンに置く。

対象: dmx22b-053 アクア・パトロール（水 / コスト4、パワー2000、
リキッド・ピープル）。text は公式行に一致。alias dm15-002 あり
（同名・同文明・同コスト・同パワー・同種族、文言は異体だが機構は
同一）。

新語彙なし。既存語彙の組み合わせ:
- 「プレイヤーをひとり選ぶ」は choose_player {as: p}（第192弾の
  確立形。変数には相対指定 "you"/"opp" が入り、player / owner /
  chooser の {var: p} が _rel 経由で解決する）。
- 「シールドの数を数える」は set_var {name: n, value: {count:
  {zone: shield, owner: {var: p}}}}（第322弾の set_var 式評価）。
- 「シールドをすべて山札に加える」は move {select: {zone: shield,
  owner: {var: p}, count: all}, to: deck, reason: put}（count: all
  は決定を出さず全候補を返す。第712弾と同一）。
- 「シャッフルする」は shuffle {player: {var: p}}（第662弾の zone
  引き数付き shuffle。player は _rel 経由で解決する）。
- 「山札の上から同じ数のカードをシールドゾーンに置く」は move
  {select: {zone: deck, owner: {var: p}, from_top: {var: n}},
  to: shield, reason: charge}（from_top は式評価され、count 無し
  なら決定を出さない。シールド化の移動は reason: charge が確立形
  （dm22ex2-068 と同一））。

テスト上の注意:
- シナリオは自分のターン1から始まる。先手のターン1にドローは無い
  （500.6）。T1696 は手札から召喚する（setup の bz 配置では CIP
  誘発は発火しない）。コスト4水は水マナ4枚（T003×2＋T010×2）で
  払うが、支払いの組み合わせが1通りしかないと pay_mana 決定自体
  が出ない（第679弾と同一）。
- シールドと山札の区別が付くよう、置き直す側のシールドには
  T004（ブロッカー）を、山札のフィラーには T001 を使う。置き直し
  後のシールド5枚はシャッフル後の山札の上5枚なので T004 が混ざる
  ことがあり、シールド＋山札の合計（T001×20＋T004×5）で照合する。
- 相手の手札・山札の枚数照合は、相手ターン開始ドロー（＋1枚）を
  見込むこと（第646弾と同一）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1696 = {
    "id": "T1696", "name": "アクア・パトロール型",
    "types": ["creature"], "civs": ["water"],
    "cost": 4, "power": 2000,
    "races": ["リキッド・ピープル"], "mana": 1,
    "text": "このクリーチャーがバトルゾーンに出た時、プレイヤーをひとり選ぶ。そのプレイヤーは自身のシールドの数を数え、それを山札に加えてシャッフルし、その後、山札の上から同じ数のカードを裏向きのまま、シールドゾーンに置く。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose_player", "as": "p"},
             {"op": "set_var", "name": "n",
              "value": {"count": {"zone": "shield",
                                  "owner": {"var": "p"}}}},
             {"op": "move",
              "select": {"zone": "shield", "owner": {"var": "p"},
                         "count": "all"},
              "to": "deck", "reason": "put"},
             {"op": "shuffle", "player": {"var": "p"}},
             {"op": "move",
              "select": {"zone": "deck", "owner": {"var": "p"},
                         "from_top": {"var": "n"}},
              "to": "shield", "reason": "charge"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot714_parse():
    d = find(PROTO, "T1696")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1696
    parse_card(d, TABLES)


def test_pilot714_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1696)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot714_invalid_forms():
    bad = copy.deepcopy(FORM_T1696)
    bad["abilities"][0]["effect"][0]["op"] = "frobnicate_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1696)
    bad["abilities"][0]["effect"][0]["as"] = 123
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _run(rules, pick, card_id="T1696", max_steps=500):
    """T1696 を手札から召喚し、CIP で pick（"you"/"opp"）のシールド
    を置き直す。choose_player に答えた直後の次の決定で返す（回答は
    次の advance() で消費され、その間に残りの効果がすべて解決する。
    第724弾の教訓。こうすると相手ターン開始ドローの前に止まるため、
    山札の枚数照合が確定する）。"""
    e = setup(rules,
              {"hand": [card_id], "mana": ["T003", "T003", "T010", "T010"],
               "shield": ["T004"] * 5},
              {"bz": [], "hand": [], "shield": ["T004"] * 5},
              filler="T001", deck_size=20)
    seen = {"summoned": False, "picked": False}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if seen["picked"]:
            return e, seen
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main" and e.s.active == 0 and not seen["summoned"]:
            hit = next((i for i, k in enumerate(keys)
                        if k == f"play:{card_id}"), None)
            assert hit is not None, keys
            e.answer([hit])
            seen["summoned"] = True
            continue
        if kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "block":
            e.answer([keys.index("no_block")])
            continue
        if kind == "choose_player":
            seen["picked"] = True
            hit = next((i for i, k in enumerate(keys)
                        if k == pick), None)
            assert hit is not None, keys
            e.answer([hit])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("ターン3に到達しなかった")


def test_pilot714_refresh_own_shields(rules):
    """自分を選ぶと、自分のシールド5枚（T004）が山札に混ざり、山札
    の上から5枚（T001）が新しいシールドになる。相手は変わらない。"""
    e, seen = _run(rules, "you")
    assert seen["summoned"] is True, seen
    assert seen["picked"] is True, seen
    # 置き直し後のシールド5枚はシャッフル後の山札の上5枚なので、
    # T004 が混ざることがある。シールド＋山札の合計で照合する。
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
    assert len(e.zlist("deck", 0)) == 20, len(e.zlist("deck", 0))
    assert sorted(_defns(e, "shield", 0) + _defns(e, "deck", 0)) == \
        ["T001"] * 20 + ["T004"] * 5, \
        _defns(e, "shield", 0) + _defns(e, "deck", 0)
    assert sorted(_defns(e, "shield", 1)) == ["T004"] * 5, \
        _defns(e, "shield", 1)
    # 返す決定は相手ターン2の charge で、相手のターン開始ドローが
    # 済んでいるため山札は19枚・手札は1枚。
    assert sorted(_defns(e, "deck", 1)) == ["T001"] * 19, \
        _defns(e, "deck", 1)
    assert sorted(_defns(e, "hand", 1)) == ["T001"], _defns(e, "hand", 1)


def test_pilot714_refresh_opponent_shields(rules):
    """相手を選ぶと、相手のシールド5枚（T004）が山札に混ざり、山札
    の上から5枚（T001）が新しいシールドになる。自分は変わらない。"""
    e, seen = _run(rules, "opp")
    assert seen["summoned"] is True, seen
    assert seen["picked"] is True, seen
    assert sorted(_defns(e, "shield", 0)) == ["T004"] * 5, \
        _defns(e, "shield", 0)
    assert sorted(_defns(e, "deck", 0)) == ["T001"] * 20, \
        _defns(e, "deck", 0)
    # 置き直し後のシールド5枚はシャッフル後の山札の上5枚なので、
    # T004 が混ざることがある。シールド＋山札＋手札（ターン開始
    # ドロー1枚）の合計で照合する。
    assert len(e.zlist("shield", 1)) == 5, len(e.zlist("shield", 1))
    assert len(e.zlist("deck", 1)) == 19, len(e.zlist("deck", 1))
    assert len(e.zlist("hand", 1)) == 1, len(e.zlist("hand", 1))
    assert sorted(_defns(e, "shield", 1) + _defns(e, "deck", 1)
                  + _defns(e, "hand", 1)) == \
        ["T001"] * 20 + ["T004"] * 5, \
        _defns(e, "shield", 1) + _defns(e, "deck", 1) \
        + _defns(e, "hand", 1)
