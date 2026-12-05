# -*- coding: utf-8 -*-
"""第699弾: dmc56-014《超竜騎神ボルガウルジャック》（evolution_base_condition）。

能力（進化クリーチャー、火・コスト7・パワー8000・アーマード・ドラゴン／
ティラノ・ドレイク）:
(1) このクリーチャーをバトルゾーンに出した時、ティラノ・ドレイクの上に
    置いた場合、相手のパワー4000以下のクリーチャーを１体破壊する。
(2) このクリーチャーが攻撃する時、このクリーチャーの下にあるカードを
    すべて見せてもよい。その中にドラゴンがあれば、アーマード・ドラゴンか
    ティラノ・ドレイク以外の、このクリーチャーよりパワーが小さい相手の
    クリーチャーを１体破壊する。（W・ブレイカー）

要点（新語彙なし）:
- (1) は第658弾の when.top 形そのまま: when {event: evolve_base,
  subject: {filter: {races: [ティラノ・ドレイク]}}, top: self}。
  subject だけではスタック深部のティラノ・ドレイクにも発火してしまうため、
  top による判定が必須。
- (2) は under_of の存在判定（races: [ドラゴン] は積集合判定）＋
  式フィルタ power_le: {sum: [{power_of: {ref: self}}, -1]}（第640弾形）で
  「このクリーチャーよりパワーが小さい」を表し、not_race_has のリスト形で
  アーマード・ドラゴン／ティラノ・ドレイクを除外する。
  「見せてもよい」は may で覆い、下のカードはエンジン上公開情報のため
  別 op は不要（第658弾と同じ）。
- 進化元は「ドラゴンまたはティラノ・ドレイク」: evolve_from の races は
  完全一致の積集合判定なので、ドラゴン・ゾンビ（T1065）は進化元になれない。
  CIP 不発の対照には純粋なドラゴン T532 を使う。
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

FORM_1681 = {
    "id": "T1681", "name": "超竜騎神ボルガウルジャック型",
    "types": ["creature", "evolution"], "civs": ["fire"],
    "cost": 7, "power": 8000, "mana": 1,
    "races": ["アーマード・ドラゴン", "ティラノ・ドレイク"],
    "evolve_from": {"races": ["ドラゴン", "ティラノ・ドレイク"]},
    "keywords": ["double_breaker"],
    "text": ("進化―自分のドラゴンまたはティラノ・ドレイク１体の上に置く。\n"
             "このクリーチャーをバトルゾーンに出した時、ティラノ・ドレイクの上に置いた場合、"
             "相手のパワー4000以下のクリーチャーを１体破壊する。\n"
             "このクリーチャーが攻撃する時、このクリーチャーの下にあるカードをすべて見せてもよい。"
             "その中にドラゴンがあれば、アーマード・ドラゴンかティラノ・ドレイク以外の、"
             "このクリーチャーよりパワーが小さい相手のクリーチャーを１体破壊する。\n"
             "W・ブレイカー"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "evolve_base",
                  "subject": {"filter": {"races": ["ティラノ・ドレイク"]}},
                  "top": "self"},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"], "power_le": 4000},
                         "count": 1}},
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
                                   "filter": {"types": ["creature"],
                                              "power_le": {"sum": [{"power_of": {"ref": "self"}}, -1]},
                                              "not_race_has": ["アーマード・ドラゴン", "ティラノ・ドレイク"]},
                                   "count": 1}},
                   ]},
              ]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot699_parse():
    d = find(PROTO, "T1681")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1681
    parse_card(d, TABLES)


def test_pilot699_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1681)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot699_invalid_forms():
    bad = copy.deepcopy(FORM_1681)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1681)
    bad["abilities"][0]["when"]["top"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, base, mid=False, attack=False, opp_bz=("T001", "T619"),
         cip_pick="T001"):
    """T1681 を進化で出す（mid なら T532→T1587→T1681 をターン1に重ねる）。
    attack ならターン3に T1681 でプレイヤーへ攻撃する。相手ターン2の最初の
    決定時点（turn==4）で墓地・手札・バトルゾーン・シールドを照合する。

    進化元の選択は候補1枚のため決定が出ず自動適用される。CIP の破壊対象だけ
    が choose_cards で出る（候補2枚の時のみ）ため、select_queue には CIP の
    対象だけを入れる。攻撃能力の破壊対象は残り1枚のため自動適用される。
    """
    select_queue = [cip_pick] if cip_pick else []
    e = setup(rules,
              {"bz": ["T532"] if mid else [base],
               "hand": ["T1681"] + (["T1587"] if mid else []),
               # T1681 は火コスト7、T1587 は闇コスト2。混合マナで両方払える。
               "mana": ["T615"] * 7 + ["T1065"] * 2,
               "shield": ["T001"] * 5},
              {"hand": [], "bz": list(opp_bz),
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = {"t1587": False, "t1681": False, "attacked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4:
            assert "T1681" in _defns(e, "bz", 0), _defns(e, "bz", 0)
            top = next(e.s.cards[c] for c in e.bz_tops(0)
                       if e.s.cards[c].defn == "T1681")
            assert [e.s.cards[c].defn for c in top.under] == (
                ["T1587", "T532"] if mid else [base]), \
                [e.s.cards[c].defn for c in top.under]
            return e
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if mid and not played["t1587"] and "play:T1587" in keys:
                e.answer([keys.index("play:T1587")])
                played["t1587"] = True
            elif not played["t1681"] and "play:T1681" in keys:
                e.answer([keys.index("play:T1681")])
                played["t1681"] = True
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
            want = select_queue[0] if select_queue else None
            hit = [i for i, k in enumerate(keys) if want and want in k]
            if hit:
                select_queue.pop(0)
            e.answer([hit[0] if hit else 0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if attack and e.s.turn == 3 and not played["attacked"] \
                    and "attack:T1681:player" in keys:
                e.answer([keys.index("attack:T1681:player")])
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


def test_cip_destroys_on_tyrano_drake_base(rules):
    """CIP: ティラノ・ドレイク T615 の上に置いた場合、相手の T001 を破壊する。"""
    e = _run(rules, base="T615")
    assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
    assert "T619" in _defns(e, "bz", 1), _defns(e, "bz", 1)


def test_cip_silent_on_dragon_base(rules):
    """CIP: ドラゴン T532 の上に置いた場合、破壊しない。"""
    e = _run(rules, base="T532", cip_pick=None)
    assert "T001" in _defns(e, "bz", 1), _defns(e, "bz", 1)
    assert "T619" in _defns(e, "bz", 1), _defns(e, "bz", 1)


def test_attack_destroys_smaller_when_dragon_under(rules):
    """攻撃時: 下にドラゴン T532 があれば、残りの T619 を破壊する。"""
    e = _run(rules, base="T615", mid=True, attack=True)
    assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
    assert "T619" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
    assert len(_defns(e, "shield", 1)) == 3, f"相手シールドが 5-2=3 になっていない: {len(_defns(e, 'shield', 1))}"


def test_attack_silent_when_no_dragon_under(rules):
    """攻撃時: 下にドラゴンが無ければ（T615 直下）、T619 を破壊しない。"""
    e = _run(rules, base="T615", attack=True)
    assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
    assert "T619" in _defns(e, "bz", 1), _defns(e, "bz", 1)
    assert len(_defns(e, "shield", 1)) == 3, f"相手シールドが 5-2=3 になっていない: {len(_defns(e, 'shield', 1))}"


def test_attack_excludes_armored_dragon(rules):
    """攻撃時: 下にドラゴンがあっても、アーマード・ドラゴン T277 は破壊しない。"""
    e = _run(rules, base="T615", mid=True, attack=True,
             opp_bz=("T001", "T277"))
    assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
    assert "T277" in _defns(e, "bz", 1), _defns(e, "bz", 1)
    assert len(_defns(e, "shield", 1)) == 3, f"相手シールドが 5-2=3 になっていない: {len(_defns(e, 'shield', 1))}"
