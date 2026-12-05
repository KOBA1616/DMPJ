"""語彙パイロット第641弾: trigger_power_comparison_with_subject
（《クイック・アボガド》の能力「パワーがこのクリーチャーより
大きい他のクリーチャーがバトルゾーンに出た時、このクリーチャー
を自分のマナゾーンに置く」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 「より大きい他のクリーチャーが出た時」は when {event: move,
  to: bz, subject: {other: true, filter: {types: [creature],
  power_ge: {sum: [{power_of: {ref: self}}, 1]}}}}。
  _subject_match は dict 値のフィルタを eval_expr で畳むため、
  power_ge の値に式が書ける（第116・126弾の filter 式と同型）。
  partial の注記「cond で表せない」は、cond ではなく subject
  フィルタの式で表すのが正解だった。
- other: true は _subject_match の「自分以外」分岐（converted
  内に move to bz＋other: true の登録先例あり）。
- マナへ置くのは move {select: {ref: self}, to: mana,
  reason: put}（原文「置く」）。
- T1566 アボガド型: dm14-038 と同形（パワー3000）。
踏み台: T143（14000・コスト5）、T004（3000・コスト3・光）、
T002（1000・コスト2）。T1566（3000）より大きいのは T143 のみ。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1566 = ("パワーがこのクリーチャーより大きい他のクリーチャーが"
             "バトルゾーンに出た時、このクリーチャーを自分のマナゾーン"
             "に置く。")

FORM_1566 = {
    "id": "T1566", "name": "T1566 アボガド型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 2, "power": 3000, "races": ["ワイルド・ベジーズ"],
    "mana": 1, "text": TEXT_1566,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"other": True,
                              "filter": {"types": ["creature"],
                                         "power_ge": {"sum": [
                                             {"power_of": {"ref": "self"}},
                                             1]}}}},
         "effect": [{"op": "move", "select": {"ref": "self"},
                     "to": "mana", "reason": "put"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot641_parse_and_skeleton():
    d = find(PROTO, "T1566")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1566
    parse_card(d, TABLES)


def test_pilot641_form_matches_json_schema():
    import copy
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1566)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot641_invalid_forms():
    bad = {**FORM_1566,
           "abilities": [{**FORM_1566["abilities"][0],
                          "when": {"event": "nope", "to": "bz",
                                   "subject": {"other": True}}}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, summon_plan=(), stop=None, limit=400):
    """charge は pass。summon_plan の (player, defn) を順に
    main で召喚する。pay_mana は先頭。"""
    state = {"summoned": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and state["summoned"] < len(summon_plan):
            p, want_defn = summon_plan[state["summoned"]]
            if d.get("player") == p:
                play = next((k for k in keys
                             if k.startswith(f"play:{want_defn}")), None)
                if play is not None:
                    e.answer([keys.index(play)])
                    state["summoned"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer([0])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot641_bigger_creature_moves_self_to_mana(rules):
    """自分よりパワーの大きい他のクリーチャーが出ると、自分が
    マナゾーンへ行く。"""
    e = setup(rules,
              {"hand": ["T143"], "mana": ["T143"] * 5,
               "bz": ["T1566"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=((0, "T143"),),
                stop=lambda e: _in_zone(e, "mana", 0, "T1566"))
    assert st["summoned"] == 1
    assert _in_zone(e, "bz", 0, "T143")
    assert _in_zone(e, "mana", 0, "T1566")


def test_pilot641_equal_power_no_trigger(rules):
    """同じパワー（3000）のクリーチャーが出ても発火しない。
    「より大きい」は厳密な不等号。"""
    e = setup(rules,
              {"hand": ["T004"], "mana": ["T004"] * 3,
               "bz": ["T1566"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=((0, "T004"),),
                stop=lambda e: _in_zone(e, "bz", 0, "T004")
                and e.s.turn >= 2)
    assert st["summoned"] == 1
    assert _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "bz", 0, "T1566")
    assert not _in_zone(e, "mana", 0, "T1566")


def test_pilot641_smaller_power_no_trigger(rules):
    """自分よりパワーの小さいクリーチャーが出ても発火しない。"""
    e = setup(rules,
              {"hand": ["T002"], "mana": ["T002"] * 2,
               "bz": ["T1566"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=((0, "T002"),),
                stop=lambda e: _in_zone(e, "bz", 0, "T002")
                and e.s.turn >= 2)
    assert st["summoned"] == 1
    assert _in_zone(e, "bz", 0, "T002")
    assert _in_zone(e, "bz", 0, "T1566")
    assert not _in_zone(e, "mana", 0, "T1566")


def test_pilot641_opponent_bigger_creature_triggers(rules):
    """相手のより大きいクリーチャーが出た時も発火する
    （「他のクリーチャー」に所有者の限定は無い）。"""
    e = setup(rules,
              {"bz": ["T1566"], "shield": ["T001"] * 5},
              {"hand": ["T143"], "mana": ["T143"] * 5,
               "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=((1, "T143"),),
                stop=lambda e: _in_zone(e, "mana", 0, "T1566"))
    assert st["summoned"] == 1
    assert _in_zone(e, "bz", 1, "T143")
    assert _in_zone(e, "mana", 0, "T1566")


def test_pilot641_no_bigger_entry_stays(rules):
    """対照: 大きいクリーチャーが出なければマナへ行かない。"""
    e = setup(rules,
              {"hand": ["T002"], "mana": ["T002"] * 2,
               "bz": ["T1566"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=(),
                stop=lambda e: e.s.turn >= 2)
    assert st["summoned"] == 0
    assert _in_zone(e, "bz", 0, "T1566")
