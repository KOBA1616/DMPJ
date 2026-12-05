# -*- coding: utf-8 -*-
"""第718弾: shield_look_play（アガサ・エルキュール型）

対象: T1700 アガサ・エルキュール型（光、コスト9、パワー13500、
デーモン・コマンド／アンノウン、T・ブレイカー）。
「相手のクリーチャーが出た時、自分のシールドをすべて見て、その中
から進化ではないデーモン・コマンド・クリーチャーを１体出してもよい。
相手が呪文を唱えた時、自分のシールドをすべて見て、その中から呪文を
１枚、コストを支払わずに唱えてもよい。」

形: 新語彙なし（既存語彙の組み合わせ）。
- 「シールドをすべて見て、その中から選ぶ」は choose {select:
  {zone: shield, look: true, ...}}（第26弾 dm26-045 の確立形。
  look: true で選択肢の正体が見える）。
- 第1条項: trigger when {event: move, to: bz, subject: {owner: opp,
  filter: {types: [creature]}}}（第三者 move 誘発の確立形）＋ may
  ＋ choose（filter: {types: [creature], races: [デーモン・コマンド],
  evolution: false}）＋ move {ref: c, zone: shield} to: bz reason: put。
- 第2条項: trigger when {event: cast, subject: {owner: opp, filter:
  {types: [spell]}}}（第642弾の確立形）＋ may ＋ play_free {select:
  {zone: shield, owner: you, look: true, filter: {types: [spell]}}}。
  h_play は bz/hold 以外のゾーンからの実行を弾かないため、シールド
  からの無償唱えがそのまま動く。

T1700 の実挙動: (1) 相手が T001 を召喚すると誘発し、may に yes と
答えてシールドから dm26rp2-054（デーモン・コマンド）を選ぶと、場に
出てシールドが1枚減る。(2) 相手が T003 を唱えると誘発し、may に yes
と答えてシールドの T003 を選ぶと、コストを支払わずに唱えられて自分
が2枚引く（シールドの T003 は墓地へ）。(3) may に no と答えると何も
起きない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1700 = {
    "id": "T1700", "name": "アガサ・エルキュール型",
    "types": ["creature"], "civs": ["light"],
    "cost": 9, "power": 13500,
    "races": ["デーモン・コマンド", "アンノウン"],
    "mana": 1, "keywords": ["triple_breaker"],
    "text": ("T・ブレイカー\n相手のクリーチャーが出た時、自分のシールドをすべて見て、"
             "その中から進化ではないデーモン・コマンド・クリーチャーを１体出してもよい。\n"
             "相手が呪文を唱えた時、自分のシールドをすべて見て、その中から呪文を１枚、"
             "コストを支払わずに唱えてもよい。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"zone": "shield", "owner": "you",
                              "look": True,
                              "filter": {"types": ["creature"],
                                         "races": ["デーモン・コマンド"],
                                         "evolution": False},
                              "count": 1},
                   "as": "c"},
                  {"op": "move",
                   "select": {"ref": "c", "zone": "shield"},
                   "to": "bz", "reason": "put"},
              ]},
         ]},
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["spell"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "play_free",
                   "select": {"zone": "shield", "owner": "you",
                              "look": True,
                              "filter": {"types": ["spell"]},
                              "count": 1}},
              ]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot718_parse():
    d = find(PROTO, "T1700")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1700
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"]
    # triple_breaker のキーワード展開が static を先頭に1件追加する
    assert len(parsed.abilities) == 3
    assert parsed.abilities[0]["kind"] == "static"
    assert parsed.abilities[0]["mod"] == {"breaks": 3}
    assert parsed.abilities[1]["kind"] == "trigger"
    assert parsed.abilities[2]["kind"] == "trigger"


def test_pilot718_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1700)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot718_invalid_forms():
    bad = copy.deepcopy(FORM_T1700)
    del bad["abilities"][0]["effect"][0]["body"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1700)
    del bad["abilities"][0]["effect"][0]["body"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1700)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["zone"] = "nowhere"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player))


def _bz_defns(e, player):
    return sorted(e.s.cards[c].defn for c in e.bz_tops(player))


def _run(rules, mode, max_steps=400):
    """mode: "creature"（相手が T001 を召喚）/ "spell"（相手が T003 を唱える）
    / "decline"（相手が T001 を召喚し、may に no と答える）。
    シールドの踏み台は dm26rp2-054（デーモン・コマンド、能力なし）
    と dm25-005（デーモン・コマンド、能力なし）。呪文の踏み台は T003。
    支払いの組み合わせが1通りしかないため pay_mana 決定は出ない
    （第679弾と同一）。"""
    if mode == "spell":
        e = setup(rules,
                  {"bz": ["T1700"], "shield": ["T003", "T003", "T001"]},
                  {"hand": ["T003"], "mana": ["T003", "T003"]},
                  filler="T001", deck_size=20)
    else:
        e = setup(rules,
                  {"bz": ["T1700"],
                   "shield": ["dm26rp2-054", "dm25-005", "T001"]},
                  {"hand": ["T001"], "mana": ["T001", "T001"]},
                  filler="T001", deck_size=20)
    resolved = {}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if mode == "creature" and kind == "charge" and d.get("player") == 0 \
                and resolved.get("chosen"):
            return e
        if mode == "decline" and kind == "charge" and d.get("player") == 0 \
                and resolved.get("may_answered"):
            return e
        if mode == "spell" and kind == "charge" and d.get("player") == 0 \
                and resolved.get("cast"):
            return e
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 1:
            if mode == "spell" and "play:T003" in keys:
                e.answer([keys.index("play:T003")])
            elif mode != "spell" and "play:T001" in keys:
                e.answer([keys.index("play:T001")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            if mode == "decline":
                resolved["may_answered"] = True
                e.answer([keys.index("no")])
            else:
                e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            if mode == "spell":
                idx = next(i for i, k in enumerate(keys) if "T003" in k)
                e.answer([idx])
                resolved["cast"] = True
            else:
                idx = next(i for i, k in enumerate(keys)
                           if "dm26rp2-054" in k)
                e.answer([idx])
                resolved["chosen"] = True
        elif kind == "attack":
            e.answer([keys.index("pass")])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止点に到達しなかった")


def test_pilot718_creature_from_shield(rules):
    """相手のクリーチャー出場で誘発し、シールドのデーモン・コマンドが場に出る。"""
    e = _run(rules, "creature")
    assert "dm26rp2-054" in _bz_defns(e, 0)
    assert _defns(e, "shield", 0) == ["T001", "dm25-005"]


def test_pilot718_spell_from_shield_free_cast(rules):
    """相手の呪文唱えで誘発し、シールドの呪文を無償で唱えて2枚引く。"""
    e = _run(rules, "spell")
    # ターン開始ドロー1枚＋シールドの T003 のドロー2枚
    assert _defns(e, "hand", 0) == ["T001", "T001", "T001"]
    assert _defns(e, "shield", 0) == ["T001", "T003"]
    assert "T003" in _defns(e, "graveyard", 0)


def test_pilot718_may_decline_nothing_happens(rules):
    """may に no と答えると、シールドも場も変わらない。"""
    e = _run(rules, "decline")
    assert _bz_defns(e, 0) == ["T1700"]
    assert _defns(e, "shield", 0) == ["T001", "dm25-005", "dm26rp2-054"]
