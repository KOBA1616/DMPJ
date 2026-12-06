# -*- coding: utf-8 -*-
"""第721弾: conditional_s_trigger（氷柱と炎弧の決断型）

対象: T1703 決断型（水/火、呪文コスト3）。実カードは
dm26ex2-025 氷柱と炎弧の決断（canon は dm23rp4-003、alias 15件）。

形: 新語彙なし（既存語彙の組み合わせ）。条件つき S・トリガーの
付与形は確立済み（プリズン・スパーク dmx11-020 と同形）:
- static {zone: shield, affects: self, if: {cmp: [{count:
  {zone: graveyard, owner: you, filter: {types: [spell]}}},
  ">=", 2]}, mod: {allow: [s_trigger]}}。
- 本体は modal {count: 2, repeat: true}（決断シリーズ
  dm23rp1-008 と同形）。モードは (1) modify で相手1体に
  deny [attack_player, attack_creature, block] を
  until_next_own_turn_start、(2) discard 1 → draw 2、
  (3) play_free で手札からコスト2以下のエレメントを出す
  （「手札から出す」は play_free の確立形）。

T1703 の実挙動: (1) 墓地に呪文が2枚あればシールドの T1703 は
s_trigger を得て、1枚では得ない。(2) 唱えてモード2を2回選ぶと
手札2枚を捨てて4枚引く。(3) モード1を2回選ぶと相手の T004 は
攻撃できなくなる。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1703 = {
    "id": "T1703", "name": "決断型",
    "types": ["spell"], "civs": ["water", "fire"],
    "cost": 3, "mana": 1,
    "text": ("自分の墓地に呪文が２枚以上あれば、自分のシールドゾーンにあるこの呪文に"
             "「S・トリガー」を与える。次の中から２回選ぶ。（同じものを選んでもよい）"
             "▶相手のクリーチャーを１体選ぶ。次の自分のターンのはじめまで、その"
             "クリーチャーは攻撃もブロックもできない。▶自分の手札を１枚捨て、カードを"
             "２枚引く。▶コスト２以下のエレメントを１つ、自分の手札から出す。"),
    "abilities": [
        {"kind": "static", "zone": "shield", "affects": "self",
         "if": {"cmp": [{"count": {"zone": "graveyard", "owner": "you",
                                   "filter": {"types": ["spell"]}}},
                        ">=", 2]},
         "mod": {"allow": ["s_trigger"]}},
    ],
    "spell": [
        {"op": "modal", "count": 2, "repeat": True,
         "modes": [
             [{"op": "modify",
               "select": {"zone": "bz", "owner": "opp",
                          "filter": {"types": ["creature"]}, "count": 1},
               "mod": {"deny": ["attack_player", "attack_creature",
                                "block"]},
               "duration": "until_next_own_turn_start"}],
             [{"op": "discard",
               "select": {"zone": "hand", "owner": "you", "count": 1}},
              {"op": "draw", "player": "you", "count": 2}],
             [{"op": "play_free",
               "select": {"zone": "hand", "owner": "you",
                          "filter": {"cost_le": 2}, "count": 1}}],
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot721_parse():
    d = find(PROTO, "T1703")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1703
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["spell"]
    assert len(parsed.abilities) == 1
    assert len(parsed.spell) == 1


def test_pilot721_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1703)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot721_invalid_forms():
    bad = copy.deepcopy(FORM_T1703)
    del bad["spell"][0]["modes"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1703)
    bad["spell"][0]["modes"][0][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1703)
    bad["abilities"][0]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player))


def test_pilot721_strigger_grant_needs_two_spells_in_graveyard(rules):
    """墓地の呪文が2枚なら s_trigger を得て、1枚では得ない。"""
    for grave, want in ((["T003", "T012"], True), (["T003"], False)):
        e = setup(rules, {"shield": ["T1703"], "graveyard": grave}, {},
                  filler="T001", deck_size=20)
        cid = next(i for i, c in enumerate(e.s.cards)
                   if c.defn == "T1703")
        assert e.permits(cid, "s_trigger") is want


def _cast_and_resolve(rules, mode):
    """T1703 を唱え、choose_mode では常に mode を選び、解決が
    終わる（T1703 が墓地に落ちる）まで進めたエンジンを返す。"""
    e = setup(rules,
              {"hand": ["T1703", "T001", "T001"],
               "mana": ["T003", "T006", "T011"]},
              {"bz": ["T004"]},
              filler="T001", deck_size=20)
    cast = False
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if cast and "T1703" in _defns(e, "graveyard", 0):
            return e
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if "play:T1703" in keys:
                e.answer([keys.index("play:T1703")])
                cast = True
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_mode":
            e.answer([keys.index(f"mode:{mode}")])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("解決が終わらなかった")


def test_pilot721_mode_discard_draw_twice(rules):
    """モード2（捨てて引く）を2回選ぶと、手札2枚が墓地へ行き
    4枚引く（手札は引いた4枚だけになる）。"""
    e = _cast_and_resolve(rules, mode=1)
    assert _defns(e, "graveyard", 0) == ["T001", "T001", "T1703"]
    assert len(e.zlist("hand", 0)) == 4


def test_pilot721_mode_deny_attack_block(rules):
    """モード1を2回選ぶと、相手の T004 は攻撃できなくなる。"""
    e = _cast_and_resolve(rules, mode=0)
    cid = next(i for i, c in enumerate(e.s.cards) if c.defn == "T004")
    assert e.permits(cid, "attack_player") is False
    assert e.permits(cid, "block") is False
