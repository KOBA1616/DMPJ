# -*- coding: utf-8 -*-
"""第705弾: civ_treatment — 自分のマナゾーンにあるツインパクトカードを、
すべての文明のカードとして扱う。

対象: dmrp08-028 エンレメン（自然 / コスト4 / パワー4000 / 種族 グランセクト）。
text は公式行に一致（by_product rp08.jsonl）。同名別刷りなし。

新語彙なし。第123弾の確立形（static {affects: {zone: mana, owner: you},
mod: {add_civs: 全5文明}}、登録先例 dmex01-014・dmrp20-046・dm25rp3-021）
に、対象をツインパクトカードだけに絞る filter: {twinpact: true} を付けた形。
第260弾の mana_all_civs（「すべての文明を持つかのようにタップする」専用で
_mana_choices の支払い計算にのみ効く）とは意味が違い、本カードの
「カードとして扱う」には使えない（マナ武装等の数え上げに漏れる）。
第1条項（CIP で山札の上から1枚目をマナに置く）は partial の既存能力をそのまま使う。

テスト上の注意:
- T018 はツインパクトの試験用 defn（クリーチャー面: 火 / コスト4、
  呪文面: 水 / コスト2）。マナにある時の base 文明は両面の和集合
  [fire, water]（実測）。add_civs 適用後は重複なく全5文明になる。
- 支払い照合は main 決定の play:T016（闇 / コスト3）の有無で取る。
  T018（火・水）だけでは闇マナが無く、エンレメンの全文明化で
  初めて闇マナとして使える。
- 停止は相手ターン開始（e.s.turn >= 2）で取る。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1687 = {
    "id": "T1687", "name": "エンレメン型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 4, "mana": 1, "power": 4000,
    "races": ["グランセクト"],
    "text": ("このクリーチャーがバトルゾーンに出た時、自分の山札の上から１枚目をマナゾーンに置く。\n"
             "自分のマナゾーンにあるツインパクトカードを、すべての文明のカードとして扱う。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "deck", "owner": "you", "from_top": 1},
                     "to": "mana", "reason": "put"}]},
        {"kind": "static",
         "affects": {"owner": "you", "zone": "mana",
                     "filter": {"twinpact": True}},
         "mod": {"add_civs": ["light", "water", "darkness", "fire", "nature"]}},
    ],
}

ALL_CIVS = ["darkness", "fire", "light", "nature", "water"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot705_parse():
    d = find(PROTO, "T1687")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1687
    parse_card(d, TABLES)


def test_pilot705_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1687)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot705_invalid_forms():
    bad = copy.deepcopy(FORM_T1687)
    bad["abilities"][1]["mod"]["add_civs"] = ["frobnicate"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1687)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _civs(e, defn, player=0):
    cids = [c for c in e.zlist("mana", player)
            if e.s.cards[c].defn == defn]
    assert len(cids) == 1, (defn, cids)
    return sorted(e.chars_ro(cids[0])["civs"])


def _drive_to_opponent_turn(e, max_steps=300):
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            return e
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手ターン開始に到達しなかった")


def test_pilot705_cip_moves_deck_top_to_mana(rules):
    """CIP: 山札の上から1枚目（T007）がマナへ。"""
    e = setup(rules,
              {"hand": ["T1687"], "mana": ["T001"] * 4,
               "deck": ["T007"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    summoned = False
    for _ in range(300):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1687" in keys:
            e.answer([keys.index("play:T1687")])
            summoned = True
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert summoned, "T1687 を出せなかった"
    assert _defns(e, "bz", 0) == ["T1687"], _defns(e, "bz", 0)
    assert sorted(_defns(e, "mana", 0)) == ["T001"] * 4 + ["T007"], \
        _defns(e, "mana", 0)
    assert _defns(e, "hand", 0) == []


def test_pilot705_twinpact_mana_counts_as_all_civs(rules):
    """特性: ツインパクトのマナだけ全5文明、非ツインパクトは変わらず。"""
    e = setup(rules,
              {"bz": ["T1687"], "mana": ["T018", "T001", "T007"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_to_opponent_turn(e)
    assert _civs(e, "T018") == ALL_CIVS, _civs(e, "T018")
    assert _civs(e, "T001") == ["nature"], _civs(e, "T001")


def test_pilot705_twinpact_mana_pays_darkness_cost(rules):
    """支払い: T018 を闇マナとして T016（闇 / コスト3）を出せる。"""
    e = setup(rules,
              {"hand": ["T016"], "bz": ["T1687"],
               "mana": ["T018", "T001", "T007"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    seen = False
    for _ in range(300):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T016" in keys:
            seen = True
            e.answer([keys.index("play:T016")])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert seen, "T016 を出せる main 決定が出なかった"
    assert _defns(e, "bz", 0) == ["T1687", "T016"], _defns(e, "bz", 0)


def test_pilot705_without_source_twinpact_stays_fire(rules):
    """対照: エンレメン不在なら T018 は火・水のみで T016 は出せない。
    出せるカードが無いと main 決定自体が省略されるため、_play_options で
    直接照合する（第708弾の形）。"""
    e = setup(rules,
              {"hand": ["T016"],
               "mana": ["T018", "T001", "T007"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert _civs(e, "T018") == ["fire", "water"], _civs(e, "T018")
    assert not any(o["key"].startswith("play:T016")
                   for o in e._play_options(0)), e._play_options(0)
    _drive_to_opponent_turn(e)
    assert _defns(e, "bz", 0) == [], _defns(e, "bz", 0)
    assert _defns(e, "hand", 0) == ["T016"], _defns(e, "hand", 0)
