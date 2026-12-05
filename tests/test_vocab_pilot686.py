# -*- coding: utf-8 -*-
"""第686弾: reveal_until_two_same_name — 同じ名前のカードが２枚出るまで
山札の上から表向きにする。

対象: dm32-018 エンペラー・ニュロン（水 / コスト5 / パワー4000、
サイバーロード。手札進化-水）。text は公式行に一致（by_product 32.jsonl）。

エンジン変更（本弾）: reveal_until に same_name: N を追加。
公開したカードのうち、N枚に達した名前のカード群を as に、それ以外の
公開カードを rest_as に束縛する。filter があればそれに合うカードだけを
数える。N枚に達しなかった（山札切れ・limit 到達）場合は as は空で、
公開したカードはすべて rest_as に入る。count との併用はしない。
defs（opvocab）＋ops（op_reveal_until）＋schema 再生成のセット。
Rust 側に reveal_until の実装は無く、スタンプは再記録しない（第654弾と
同一の扱い）。

形: CIP trigger when {event: move, to: bz, subject: self}。手札進化は
対象カード側で evolve_zone: hand＋evolve_from {civs: [water]}
（dm32-003 の確立形）。「その２枚を自分の手札に加え」は move
{to: hand, reason: put}（手札加えの put は123件の前例）。「その後山札を
シャッフルする」は op: shuffle（dm26ex4-030 の確立形）。

テスト上の注意:
- 山札の指定順序は逆順でトップになる。deck: [T003, T030, T003] は
  上から [T003, T030, T003]（回文のため同じ）。対照は [T031, T030, T003]
  で上から [T003, T030, T031]。
- filler は T001 にする（T003 を filler にするとシールド配置が指定山札の
  T003 を奪う）。deck_left=[3, None] で山札を指定3枚だけに絞る
  （絞らないと filler の同名が後からペアを作ってしまう）。
- 先手のターン1にはドローが無い（500.6）。初期手札は指定分のみ。
- 停止条件は手札・山札の状態で取る（CIP 解決直後は相手ターンに進むため、
  e.s.turn での停止は使わない）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1630 = {
    "id": "T1630", "name": "エンペラー・ニュロン型",
    "types": ["creature"], "civs": ["water"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["サイバーロード"],
    "text": ("このクリーチャーをバトルゾーンに出した時、自分の山札の上から、"
             "同じ名前のカードが２枚出るまで表向きにする。その２枚を自分の手札に加え、"
             "その後山札をシャッフルする。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "reveal_until", "same_name": 2,
              "as": "pair", "rest_as": "shown_rest"},
             {"op": "move",
              "select": {"ref": "pair", "count": "all"},
              "to": "hand", "reason": "put"},
             {"op": "shuffle"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _hand_defns(e, player):
    return [e.s.cards[c].defn for c in e.zlist("hand", player)]


def _drive(e, stop, summons=None, limit=800):
    summons = list(summons or [])
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and summons:
            want = f"play:{summons[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                summons.pop(0)
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def _setup(rules, deck):
    return setup(rules,
                 {"hand": ["T1630"],
                  "mana": ["T003", "T003", "T003", "T003", "T003"],
                  "deck": deck},
                 {},
                 filler="T001", deck_size=20, deck_left=[3, None])


def test_pilot686_parse():
    d = find(PROTO, "T1630")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1630
    parse_card(d, TABLES)


def test_pilot686_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1630)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot686_invalid_forms():
    bad = copy.deepcopy(FORM_T1630)
    del bad["abilities"][0]["effect"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1630)
    bad2["abilities"][0]["effect"][0]["same_name"] = [1, 2]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot686_pair_found_goes_to_hand(rules):
    """山札の上から [T003, T030, T003] を公開し、2枚の T003 が手札に加わる。
    残りの T030 は山札に残る（シャッフル後も山札1枚）。"""
    e = _setup(rules, ["T003", "T030", "T003"])
    _drive(e, lambda e: _hand_defns(e, 0) == ["T003", "T003"],
           summons=["T1630"])
    assert _hand_defns(e, 0) == ["T003", "T003"]
    assert _in_bz(e, "T1630")
    assert len(e.zlist("deck", 0)) == 1
    assert e.s.cards[e.zlist("deck", 0)[0]].defn == "T030"


def _in_bz(e, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist("bz", 0))


def test_pilot686_no_pair_nothing_to_hand(rules):
    """山札の上から [T003, T030, T031] を公開しても同名2枚が出ないため、
    手札は増えない。公開した3枚は山札に残る（シャッフル後も山札3枚）。"""
    e = _setup(rules, ["T031", "T030", "T003"])
    _drive(e, lambda e: e.s.turn >= 2, summons=["T1630"])
    assert _hand_defns(e, 0) == []
    assert _in_bz(e, "T1630")
    assert len(e.zlist("deck", 0)) == 3
