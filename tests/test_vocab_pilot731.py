"""第731弾パイロット: accel（アクセル。クロスされている時に能力を得る）。

実カード dm17-037 巡霊者サーフィー（光コスト3）の形:
「アクセル。このクリーチャーが破壊された時、このクリーチャーにクロスされて
いたクロスギアの数と同じ枚数、カードを引いてもよい。」

ラベル・ドリフトだった: accel: true は第175弾で能力キーとして実装済みで、
クロス枚数の式 {crossed_count: {ref: self}}（LKI 参照対応）も第170弾で
検証済み（proto T353 が dm17-037 の非アクセル形そのもの）。本弾は
trigger に accel: true を付けた形が、クロスされていない時は発火せず、
クロスされていた時は LKI で枚数を読むことを検証する。

T1714 サーフィー型で検証する:
(1) ギア2枚をクロスして破壊 → 2枚引く。
(2) クロスせず破壊 → アクセルの門が閉じていて引かない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_DM17_037 = {
    "id": "dm17-037",
    "name": "巡霊者サーフィー",
    "types": ["creature"],
    "civs": ["light"],
    "cost": 3,
    "power": 2500,
    "races": ["コスモ・ウォーカー"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger", "accel": True,
         "when": {"event": "move", "subject": "self", "to": "graveyard",
                  "reason": "destroy"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "draw", "count": {"crossed_count": {"ref": "self"}}},
             ]},
         ]},
    ],
    "text": "アクセル（このクリーチャーにクロスギアがクロスされている時、このクリーチャーは次の能力を得る）。このクリーチャーが破壊された時、このクリーチャーにクロスされていたクロスギアの数と同じ枚数、カードを引いてもよい。",
    "source": {"official": "dm17-037", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot731_parse():
    parse_card(copy.deepcopy(FORM_DM17_037), TABLES)
    parse_card(find(PROTO, "T1714"), TABLES)


def test_pilot731_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM17_037)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot731_invalid_forms():
    bad = copy.deepcopy(FORM_DM17_037)
    bad["abilities"][0]["accel"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM17_037)
    bad["abilities"][0]["effect"][0]["body"][0]["count"] = {"crossed_count": {"ref": 1}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _bz(e, p, defn):
    return next(c for c in e.bz_tops(p) if e.s.cards[c].defn == defn)


def _cross(e, gear_defn, host_defn, player=0):
    e.s.cards[_bz(e, player, gear_defn)].crossed = e.s.ref(_bz(e, player, host_defn))


def _destroy_and_answer_may(e, c):
    e._push(e.ev_task({"ev": "move", "subject": e.s.ref(c), "to": "graveyard",
                       "reason": "destroy"}))
    for _ in range(60):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "yes_no":
            e.answer([_keys(d).index("yes")])
            continue
        if d["kind"] in ("charge", "main", "attack"):
            break
        e.answer([0])


def test_pilot731_crossed_draws(rules):
    e = setup(rules, {"bz": ["T1714", "T343", "T349"], "hand": ["T001"]}, {})
    _cross(e, "T343", "T1714")
    _cross(e, "T349", "T1714")
    hand_before = len(e.zlist("hand", 0))
    _destroy_and_answer_may(e, _bz(e, 0, "T1714"))
    assert len(e.zlist("hand", 0)) == hand_before + 2


def test_pilot731_uncrossed_no_draw(rules):
    e = setup(rules, {"bz": ["T1714"], "hand": ["T001"]}, {})
    hand_before = len(e.zlist("hand", 0))
    _destroy_and_answer_may(e, _bz(e, 0, "T1714"))
    assert len(e.zlist("hand", 0)) == hand_before
