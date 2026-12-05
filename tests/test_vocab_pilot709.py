# -*- coding: utf-8 -*-
"""第709弾: first_attacker_destroy — 次の相手のターンに、攻撃した光以外の
クリーチャー１体目を破壊する。

対象: dm25-039 ブレード・サークル（光 / コスト4、呪文）。text は公式行に
一致（by_product 25.jsonl）。同名別刷りなし。

新語彙なし。形は既存語彙の組み合わせ:
- 「次の相手のターン」は delayed_trigger の duration:
  until_next_own_turn_start（dm18-036 の modify と同一の期間指定。
  遅延誘発での先例もある）。
- 「光以外のクリーチャー１体目」は when {event: attack, subject:
  {owner: opp, filter: {types: [creature], not_civs: [light]}}} に
  once: true（delayed_trigger の既定。初回の一致で消費される）を組み
  合わせる。ord {kind: attack, eq: 1} ではダメな点に注意: ord は
  フィルタ前の全攻撃を数えるため、１体目の攻撃者が光だと非光の
  ２体目で発火しなくなる。once＋subject フィルタなら「光以外の
  攻撃者のうち最初の１体」を正しく拾う。
- 破壊は destroy {select: {ref: event.subject}}（dm01-028 の遅延誘発と
  同一形）。

テスト上の注意:
- 呪文はターン1の main で唱える（key は "play:T1691"）。マナは光4枚
  （T004×4）で、支払い組み合わせが1通りのため pay_mana 決定は出ない。
- 相手の攻撃クリーチャーは setup の bz に置く（entered_turn=0 で
  召喚酔いなし）。ターン2の相手の攻撃決定で拾う。
- 攻撃宣言時に遅延誘発が発火して攻撃者が破壊されると、その攻撃は
  不成立になる（シールドは減らない）。
- ブレイク後の choose_shields は裏向きのため key が全て "shield"。
  options の cid から defn を見て選ぶ（第706弾と同一）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1691 = {
    "id": "T1691", "name": "ブレード・サークル型",
    "types": ["spell"], "civs": ["light"],
    "cost": 4, "mana": 1,
    "text": "次の相手のターンに、攻撃した光以外のクリーチャー１体目を破壊する。",
    "spell": [
        {"op": "delayed_trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"],
                                         "not_civs": ["light"]}}},
         "effect": [{"op": "destroy",
                     "select": {"ref": "event.subject"}}],
         "duration": "until_next_own_turn_start"},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot709_parse():
    d = find(PROTO, "T1691")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1691
    parse_card(d, TABLES)


def test_pilot709_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1691)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot709_invalid_forms():
    # delayed_trigger の when は 'any' 型のため、when 内の event 不正値は
    # parse では弾かれない。invalid 題材は op 名と duration で取る。
    bad = copy.deepcopy(FORM_T1691)
    bad["spell"][0]["op"] = "frobnicate_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1691)
    bad["spell"][0]["duration"] = "forever_and_ever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _run(rules, opp_bz, first_attacker, second_attacker=None,
         max_steps=400, spell_id="T1691"):
    """T1691 をターン1に唱え、ターン2の相手の攻撃を観測する。
    first_attacker で最初に攻撃させ、second_attacker があればその後で
    攻撃させる。ターン3（自分のターン）の最初の決定で返す。"""
    e = setup(rules,
              {"hand": [spell_id], "mana": ["T004"] * 4,
               "shield": ["T001"] * 5},
              {"bz": opp_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cast = False
    attacked = []
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 3:
            return e, cast, attacked
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main" and e.s.active == 0 and not cast:
            hit = next((i for i, k in enumerate(keys)
                        if k in (f"play:{spell_id}",
                                 f"summon:{spell_id}")), None)
            if hit is not None:
                e.answer([hit])
                cast = True
            else:
                e.answer([keys.index("pass")])
            continue
        if kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
            continue
        if kind == "attack" and e.s.active == 1:
            want = first_attacker if len(attacked) == 0 else second_attacker
            hit = None
            if want is not None:
                hit = next((i for i, k in enumerate(keys)
                            if k.startswith(f"attack:{want}:player")), None)
            if hit is not None:
                e.answer([hit])
                attacked.append(want)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
            continue
        if kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "choose_shields":
            e.answer(list(range(d["min"])))
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("ターン3に到達しなかった")


def test_pilot709_first_nonlight_attacker_destroyed(rules):
    """光以外のクリーチャーが最初に攻撃すると破壊され、シールドは
    ブレイクされない。"""
    e, cast, attacked = _run(rules, ["T005"], "T005")
    assert cast, "呪文を唱えられなかった"
    assert attacked == ["T005"], attacked
    assert _defns(e, "graveyard", 1) == ["T005"], _defns(e, "graveyard", 1)
    assert _defns(e, "shield", 0) == ["T001"] * 5, _defns(e, "shield", 0)


def test_pilot709_light_first_then_nonlight_destroyed(rules):
    """１体目が光なら破壊されずシールドをブレイクし、２体目の光以外が
    破壊される（once＋subject フィルタの意味）。"""
    e, cast, attacked = _run(rules, ["T004", "T005"], "T004", "T005")
    assert cast, "呪文を唱えられなかった"
    assert attacked == ["T004", "T005"], attacked
    assert "T004" in _defns(e, "bz", 1), _defns(e, "bz", 1)
    assert _defns(e, "graveyard", 1) == ["T005"], _defns(e, "graveyard", 1)
    assert _defns(e, "shield", 0) == ["T001"] * 4, _defns(e, "shield", 0)
    # ブレイクされた自分のシールドは自分の手札へ（ターン3開始ドローと合わせて2枚）。
    # 相手の手札はターン2開始ドロー1枚のみ。
    assert sorted(_defns(e, "hand", 0)) == ["T001"] * 2, _defns(e, "hand", 0)
    assert sorted(_defns(e, "hand", 1)) == ["T001"], _defns(e, "hand", 1)
