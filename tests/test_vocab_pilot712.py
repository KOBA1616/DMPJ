# -*- coding: utf-8 -*-
"""第712弾: declare_civ — 相手プレイヤーを攻撃してブロックされなかった
時、文明をひとつ選び、相手は選ばれた文明の手札をすべて捨て、その枚数
だけ自分のシールドを見てもよい。

対象: dmc44-030 神滅海王グラン・ベルゼ（水／闇 / コスト7、パワー9000）。
text は公式行に一致。「マナゾーンに置く時タップして置く」は多色
カードの既定（405.1）で満たされるため能力なし（第731弾と同一）。

新語彙なし。既存語彙の組み合わせ:
- 「攻撃してブロックされなかった時」は attack_unblocked 誘発
  （when {event: attack_unblocked, subject: self}。第641弾の確立形。
  ブレイクの前に発火する）。
- 「文明をひとつ選ぶ」は choose_civ {as: c}（宣言プリミティブ。
  GameState.declares に入る）。
- 「選ばれた文明のカードをすべて捨てる」は choose {select:
  {zone: hand, owner: opp, filter: {civs: {declared: c}}, count: all},
  as: d}＋move {select: {ref: d}, to: graveyard, reason: discard}
  （「すべて捨てる」の確立形。count: all は決定を出さず全候補を
  返す）。「手札を見せ」は op としては表さない（第740弾と同一）。
- 「捨てた枚数だけシールドを見てもよい」は may＋choose {select:
  {zone: shield, owner: you, look: true, count: {count: {ref: d}}}}
  （シールドを見る処理は choose（look）の dm26-045 の先例。count
  は {count: {ref: d}} の式で捨てた枚数を読む。第734弾の教訓）。

テスト上の注意:
- シナリオは自分のターン1から始まる。手札は空で、先手のターン1に
  ドローは無い（500.6）。T1694 は setup の bz に置く
  （entered_turn=0 で召喚酔いなし）。
- 相手の手札は T056（闇）×2＋T001（自然）×2。闇を選ぶと2枚捨てて
  シールドを2枚見、光を選ぶと0枚捨ててシールドを0枚見る。
- choose_shields の選択肢は裏向きのため key が全て "shield"。
  options の cid から defn を見て選ぶ（第706弾と同一）。
- 移動の後に束縛したカードを数える時は、move に as: を付けて再束縛
  すること。ゾーン移動で ref の世代が進むため、移動前の束縛は
  {count: {ref: d}} で 0 になる（第629弾の教訓と同一）。
- ブレイクされたシールドはシールドの持ち主の手札へ行く。相手の
  シールドをブレイクした時の手札枚数の照合は持ち主を間違えないこと
  （第709弾の教訓）。
- ブロックの対照では相手の T004（ブロッカー）がブロックし、バトル
  で T004 が破壊され、誘発は発火しない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1694 = {
    "id": "T1694", "name": "神滅海王グラン・ベルゼ型",
    "types": ["creature"], "civs": ["water", "darkness"],
    "cost": 7, "power": 9000,
    "races": ["ポセイディア・ドラゴン", "ドラゴン・ゾンビ"], "mana": 1,
    "text": "マナゾーンに置く時、このカードはタップして置く。\nこのクリーチャーが相手プレイヤーを攻撃してブロックされなかった時、文明をひとつ選ぶ。相手は手札を見せ、選ばれた文明のカードをすべて捨てる。その後、相手が捨てた手札の枚数だけ、自分のシールドを見てもよい。\nW・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)",
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack_unblocked", "subject": "self"},
         "effect": [
             {"op": "choose_civ", "as": "c"},
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp",
                         "filter": {"civs": {"declared": "c"}},
                         "count": "all"},
              "as": "d"},
             {"op": "move",
              "select": {"ref": "d"},
              "to": "graveyard", "reason": "discard", "as": "d"},
             {"op": "may",
              "body": [{"op": "choose",
                        "select": {"zone": "shield", "owner": "you",
                                   "look": True,
                                   "count": {"count": {"ref": "d"}}},
                        "as": "s"}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot712_parse():
    d = find(PROTO, "T1694")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1694
    parse_card(d, TABLES)


def test_pilot712_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1694)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot712_invalid_forms():
    bad = copy.deepcopy(FORM_T1694)
    bad["abilities"][0]["effect"][0]["op"] = "frobnicate_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1694)
    bad["abilities"][0]["effect"][0]["as"] = 123
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player=0):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _run(rules, civ, blocker=None, card_id="T1694", max_steps=500):
    """T1694 で相手プレイヤーを攻撃する。blocker があれば相手はそれで
    ブロックする。civ で宣言する文明を選ぶ。自分のターン2（turn 3）
    の最初の決定で返し、観測した決定の記録も返す。"""
    opp_bz = [blocker] if blocker else []
    e = setup(rules,
              {"bz": [card_id], "shield": ["T001"] * 5},
              {"bz": opp_bz, "hand": ["T056", "T056", "T001", "T001"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    seen = {"civ_choice": False, "may": False, "look_min": None}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 3:
            return e, seen
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "attack" and e.s.active == 0 and not attacked:
            hit = next((i for i, k in enumerate(keys)
                        if k == f"attack:{card_id}:player"), None)
            assert hit is not None, keys
            e.answer([hit])
            attacked = True
            continue
        if kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "block":
            if blocker is None:
                e.answer([keys.index("no_block")])
            else:
                hit = next((i for i, k in enumerate(keys)
                            if k.startswith(f"bz:{blocker}:")), None)
                assert hit is not None, keys
                e.answer([hit])
            continue
        if kind == "choose_civ":
            seen["civ_choice"] = True
            hit = next((i for i, k in enumerate(keys)
                        if k == f"civ:{civ}"), None)
            assert hit is not None, keys
            e.answer([hit])
            continue
        if kind == "yes_no":
            seen["may"] = True
            e.answer([keys.index("yes")])
            continue
        if kind == "choose_cards":
            # シールドを見る選択（look）。捨てた枚数が min になる。
            seen["look_min"] = d.get("min")
            e.answer(list(range(d["min"])))
            continue
        if kind == "choose_shields":
            e.answer(list(range(d["min"])))
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("ターン3に到達しなかった")


def test_pilot712_declare_darkness_discards_two(rules):
    """闇を選ぶと相手の闇の手札2枚が捨てられ、シールドを2枚見る。
    その後 W・ブレイカーでシールドが2枚ブレイクされる。"""
    e, seen = _run(rules, "darkness")
    assert seen["civ_choice"] is True, seen
    assert seen["may"] is True, seen
    assert seen["look_min"] == 2, seen
    assert sorted(_defns(e, "hand", 1)) == ["T001"] * 5, _defns(e, "hand", 1)
    assert sorted(_defns(e, "graveyard", 1)) == ["T056", "T056"], _defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 1)) == 3, len(e.zlist("shield", 1))


def test_pilot712_declare_light_discards_none(rules):
    """光を選ぶと捨てる手札は無く、シールドを見る選択も出ない。
    ブレイク自体は行われる。"""
    e, seen = _run(rules, "light")
    assert seen["civ_choice"] is True, seen
    assert seen["may"] is True, seen
    assert seen["look_min"] is None, seen
    # ブレイクされた相手のシールドは相手の手札へ行くため、手札は
    # 4枚＋ターン開始ドロー1枚＋ブレイク2枚＝7枚（第709弾の教訓）。
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T001", "T001", "T001", "T001", "T056", "T056"], _defns(e, "hand", 1)
    assert _defns(e, "graveyard", 1) == [], _defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 1)) == 3, len(e.zlist("shield", 1))


def test_pilot712_blocked_no_trigger(rules):
    """ブロックされると attack_unblocked 誘発は発火せず、文明選択も
    捨ても起きない。バトルでブロッカーが破壊される。"""
    e, seen = _run(rules, "darkness", blocker="T004")
    assert seen["civ_choice"] is False, seen
    assert seen["may"] is False, seen
    assert seen["look_min"] is None, seen
    assert _bz_defns(e, 0) == ["T1694"], _bz_defns(e, 0)
    assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
    assert _defns(e, "graveyard", 1) == ["T004"], _defns(e, "graveyard", 1)
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T001", "T001", "T056", "T056"], _defns(e, "hand", 1)
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
