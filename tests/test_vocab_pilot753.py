"""第753弾パイロット: conditional_resummon（墓地にいる間の監視＋ターンの終わりに出す）。

実カード dmsd16-011 暴毛猫 ギリゾンビ:
「カードが自分の墓地からバトルゾーンに置かれた時、このクリーチャーが
自分の墓地にあれば、そのターンの終わりに、このクリーチャーを
バトルゾーンに出してもよい」

形: 新語彙なし。
- 墓地で機能する誘発は zone: graveyard の trigger（dm22ex1-085
  グルルの確立形）。when は {event: move, from: graveyard, to: bz,
  subject: {owner: you}} で、自分の墓地から場に出るカード全般を見る。
- 「そのターンの終わりに」は delayed_trigger {when: {event: turn_end}}
  （忍者ストライクの確立形）。遅延効果の中では ref: self が墓地の
  自分自身を指し（グルルの move {ref: self} と同じ）、残っていれば
  may で出す。出てしまっていれば参照は失効し何も起きない。

T1738 ギリゾンビ型で検証する。墓地から場への移動は、破壊されて
墓地から戻る T1737 ウッキー型の自己復帰で起こす:
(1) 相手ターンに T1737 が墓地から戻る → そのターンの終わりに
    T1738 を出せる（出す）。
(2) 同じ流れで出さない選択もできる（対照）。
(3) T1737 がタップして破壊され戻らない → 終わりにも出ない（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_ABILITY = {
    "kind": "trigger",
    "zone": "graveyard",
    "when": {"event": "move", "from": "graveyard", "to": "bz",
             "subject": {"owner": "you"}},
    "effect": [
        {"op": "delayed_trigger",
         "when": {"event": "turn_end"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"ref": "self", "count": 1},
                  "to": "bz", "reason": "put"}]}]},
    ],
}

FORM_DMSD16_011 = {
    "id": "dmsd16-011",
    "name": "暴毛猫 ギリゾンビ",
    "types": ["creature"],
    "civs": ["darkness"],
    "cost": 5,
    "power": 5000,
    "races": ["マフィ・ギャング"],
    "mana": 1,
    "keywords": ["blocker"],
    "text": "ブロッカー（このクリーチャーをタップして、相手クリーチャーの攻撃先をこのクリーチャーに変更してもよい）\nカードが自分の墓地からバトルゾーンに置かれた時、このクリーチャーが自分の墓地にあれば、そのターンの終わりに、このクリーチャーをバトルゾーンに出してもよい。",
    "abilities": [_ABILITY],
    "source": {"official": "dmsd16-011", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot753_parse():
    parse_card(copy.deepcopy(FORM_DMSD16_011), TABLES)
    parse_card(find(PROTO, "T1738"), TABLES)


def test_pilot753_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMSD16_011)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot753_invalid_forms():
    bad = copy.deepcopy(FORM_DMSD16_011)
    bad["abilities"][0]["effect"][0]["effect"][0]["body"][0]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMSD16_011)
    bad["abilities"][0]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, attack_first, may_answer):
    s = e.s
    cast = False
    attacked = False
    may_done = False
    for _ in range(600):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 1 and not cast \
                and "play:T500" in keys:
            cast = True
            e.answer([keys.index("play:T500")])
        elif kind == "attack" and d["player"] == 0 and attack_first \
                and not attacked and "attack:T1737:player" in keys:
            attacked = True
            e.answer([keys.index("attack:T1737:player")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no" and cast and not may_done:
            may_done = True
            e.answer([keys.index(may_answer)])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if cast and may_done and s.active == 0:
            return
        if cast and may_answer is None and s.turn >= 5:
            return


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules):
    return scenario.build(rules, {
        "p0": {"bz": ["T1737"], "graveyard": ["T1738"],
               "deck": ["T001"] * 8, "shield": ["T001"] * 3},
        "p1": {"hand": ["T500"], "mana": ["T008"] * 5,
               "deck": ["T001"] * 8, "shield": ["T001"] * 3},
        "seed": 5})


def test_pilot753_end_of_turn_put_self(rules):
    e = _setup(rules)
    _drive(e, attack_first=False, may_answer="yes")
    assert "T1737" in _bz(e, 0)               # 墓地から戻った
    assert "T1738" in _bz(e, 0)               # 終わりに出た
    assert _defns(e, "graveyard", 0) == []


def test_pilot753_end_of_turn_decline(rules):
    e = _setup(rules)
    _drive(e, attack_first=False, may_answer="no")
    assert "T1737" in _bz(e, 0)
    assert "T1738" not in _bz(e, 0)           # 出さない選択もできる
    assert _defns(e, "graveyard", 0) == ["T1738"]


def test_pilot753_no_graveyard_put_no_trigger(rules):
    e = _setup(rules)
    _drive(e, attack_first=True, may_answer=None)
    assert "T1737" not in _bz(e, 0)           # タップして破壊され戻らない
    assert "T1738" not in _bz(e, 0)           # 誘発しないので出ない
    assert sorted(_defns(e, "graveyard", 0)) == ["T1737", "T1738"]
