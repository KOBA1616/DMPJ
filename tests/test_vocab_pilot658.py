# -*- coding: utf-8 -*-
"""第658弾: dm23-003《九龍騎神ドラン・ギレオス》（cards_under_this_creature）。

能力（進化クリーチャー、闇・コスト7・パワー7000・ドラゴン・ゾンビ／ティラノ・ドレイク）:
(1) このクリーチャーをバトルゾーンに出した時、ティラノ・ドレイクの上に置いた場合、
    相手の手札を見てその中から１枚選び、捨てさせる。
(2) このクリーチャーが攻撃する時、このクリーチャーの下にあるカードをすべて見せてもよい。
    その中にドラゴンがあれば、相手のアンタップされているクリーチャーを１体破壊する。
    （W・ブレイカー）

要点（第658弾の新語彙）:
- (1) は evolve_base レコードの top（重ねられたカード）で判定する。when に
  ``top: self`` を新設（defs/schema/events の3点＋ Rust when_match の対応）。
  subject だけのフィルタでは、ティラノ・ドレイクが直接の進化元でなく
  スタックの深部にある場合にも発火してしまい不正確なため、top による判定が必須。
- (2) は under_of の存在判定（races: [ドラゴン] は積集合判定。ドラゴン・ゾンビは
  races 要素に「ドラゴン」を含まないので当たらない）。「見せてもよい」は may で
  覆い、下のカードはエンジン上公開情報のため別 op は不要。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1586 = {
    "id": "T1586", "name": "ドラン・ギレオス型",
    "types": ["creature", "evolution"], "civs": ["darkness"],
    "cost": 7, "power": 7000,
    "races": ["ドラゴン・ゾンビ", "ティラノ・ドレイク"], "mana": 1,
    "text": ("進化―自分のドラゴン・ゾンビまたはティラノ・ドレイク１体の上に置く。\n"
             "このクリーチャーをバトルゾーンに出した時、ティラノ・ドレイクの上に置いた場合、"
             "相手の手札を見てその中から１枚選び、捨てさせる。\n"
             "このクリーチャーが攻撃する時、このクリーチャーの下にあるカードをすべて見せてもよい。"
             "その中にドラゴンがあれば、相手のアンタップされているクリーチャーを１体破壊する。\n"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）"),
    "evolve_from": {"races": ["ドラゴン・ゾンビ", "ティラノ・ドレイク"]},
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "evolve_base",
                  "subject": {"filter": {"races": ["ティラノ・ドレイク"]}},
                  "top": "self"},
         "effect": [
             {"op": "discard",
              "select": {"zone": "hand", "owner": "opp", "look": True, "count": 1}},
         ]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "if",
                   "cond": {"exists": {"under_of": {"ref": "self"},
                                       "filter": {"races": ["ドラゴン"]}}},
                   "then": [
                       {"op": "destroy",
                        "select": {"zone": "bz", "owner": "opp",
                                   "filter": {"tapped": False, "types": ["creature"]},
                                   "count": 1}},
                   ]},
              ]},
         ]},
    ],
}
FORM_1587 = {
    "id": "T1587", "name": "ティラノ・ドレイク進化試験獣",
    "types": ["creature", "evolution"], "civs": ["darkness"],
    "cost": 2, "power": 3000,
    "races": ["ティラノ・ドレイク"], "mana": 1,
    "text": "進化―自分のドラゴン１体の上に置く。（試験用フィクスチャ: 第658弾の攻撃能力の検証用中間層）",
    "evolve_from": {"races": ["ドラゴン"]},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot658_parse_and_skeleton():
    d = find(PROTO, "T1586")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1586
    parse_card(d, TABLES)
    d7 = find(PROTO, "T1587")
    assert {k: v for k, v in d7.items() if k != "source"} == FORM_1587
    parse_card(d7, TABLES)


def test_pilot658_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1586, FORM_1587):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot658_invalid_forms():
    bad = copy.deepcopy(FORM_1586)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1586)
    bad["abilities"][0]["when"]["top"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, base, mid=False, attack=False):
    """T1586 を進化で出す（mid なら T532→T1587→T1586 をターン1に重ねる）。
    attack ならターン3に T1586 でプレイヤーへ攻撃する。相手ターン2の最初の
    決定時点（turn==4）で墓地・手札・バトルゾーン・シールドを照合する。

    選択の順序は想定キューで管理する。CIP の捨て札は T619（相手手札の指定札）、
    攻撃能力の破壊対象は T001（相手のアンタップ・クリーチャー）。
    """
    select_queue = []
    if mid:
        select_queue.append("T532")      # T1587 の進化元
        select_queue.append("T1587")     # T1586 の進化元
    else:
        select_queue.append(base)        # T1586 の進化元
    select_queue.append("T619")          # CIP の捨て札（発火時のみ消費される）
    if attack:
        select_queue.append("T001")      # 攻撃能力の破壊対象
    seen = {"discard": False, "destroy_sel": False}
    e = setup(rules,
              {"bz": ["T532"] if mid else [base],
               "hand": ["T1586"] + (["T1587"] if mid else []),
               "mana": ["T1065"] * 9,
               "shield": ["T001"] * 5},
              {"hand": ["T619"], "bz": ["T001"] if attack else [],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = {"t1587": False, "t1586": False, "attacked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4:
            assert "T1586" in _defns(e, "bz", 0), _defns(e, "bz", 0)
            top = next(e.s.cards[c] for c in e.bz_tops(0) if e.s.cards[c].defn == "T1586")
            assert [e.s.cards[c].defn for c in top.under] == (["T1587", "T532"] if mid else [base]), \
                [e.s.cards[c].defn for c in top.under]
            if attack:
                # 破壊は状態で判定する（対象が1枚だけの選択は決定が出ず自動適用されるため）
                if mid:
                    assert "T001" not in _defns(e, "bz", 1), _defns(e, "bz", 1)
                    assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                else:
                    assert "T001" in _defns(e, "bz", 1), _defns(e, "bz", 1)
                    assert "T001" not in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                assert len(_defns(e, "shield", 1)) == 3, f"相手シールドが 5-2=3 になっていない: {len(_defns(e, 'shield', 1))}"
            if base == "T615" or mid:
                assert "T619" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
            else:
                assert "T619" not in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                assert "T619" in _defns(e, "hand", 1), _defns(e, "hand", 1)
            return seen
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if mid and not played["t1587"] and "play:T1587" in keys:
                e.answer([keys.index("play:T1587")])
                played["t1587"] = True
            elif not played["t1586"] and "play:T1586" in keys:
                e.answer([keys.index("play:T1586")])
                played["t1586"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            # 候補が1枚だけの選択は決定が出ず自動適用されるため、ここに来るのは
            # 複数候補の選択だけ。想定キューに合う札があればそれを、無ければ先頭を選ぶ。
            want = select_queue[0] if select_queue else None
            hit = [i for i, k in enumerate(keys) if want and want in k]
            if want == "T619":
                seen["discard"] = True
            if want == "T001":
                seen["destroy_sel"] = True
            if hit:
                select_queue.pop(0)
            e.answer([hit[0] if hit else 0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if attack and e.s.turn == 3 and not played["attacked"] and "attack:T1586:player" in keys:
                e.answer([keys.index("attack:T1586:player")])
                played["attacked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("ターン4の照合に到達しなかった")


def test_cip_fires_on_tyrano_drake_base(rules):
    """CIP: ティラノ・ドレイク T615 の上に置いた場合、相手の手札を1枚捨てさせる。"""
    _run(rules, base="T615")


def test_cip_silent_on_dragon_zombie_base(rules):
    """CIP: ドラゴン・ゾンビ T1065 の上に置いた場合、捨てさせない。"""
    _run(rules, base="T1065")


def test_attack_destroys_untapped_when_dragon_under(rules):
    """攻撃時: 下にドラゴン T532 があれば、相手のアンタップ・クリーチャー T001 を破壊する。"""
    _run(rules, base="T615", mid=True, attack=True)


def test_attack_silent_when_no_dragon_under(rules):
    """攻撃時: 下にドラゴンが無ければ（T615 直下）、相手クリーチャーを破壊しない。"""
    _run(rules, base="T615", attack=True)
