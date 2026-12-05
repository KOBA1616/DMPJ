# -*- coding: utf-8 -*-
"""第665弾: dmc66-022《破壊と誕生の神殿》（cost_eq_card_cost）。

火／自然・コスト6の呪文:
「パワー5000以下の相手のクリーチャーを１体破壊する。相手がそのクリーチャーを
墓地に置いた時、自分の山札を見る。その中から、墓地に置かれた相手のクリーチャーと
コストが同じクリーチャーを１体選び、バトルゾーンに出してもよい。その後、
山札をシャッフルする。」
（「マナゾーンに置く時、このカードはタップして置く」は多色カードの一般則
（core の移動処理で自動）のため面項目なし。dm37-s05 の先例。）

要点（第665弾。新語彙なし）:
- 「コストが同じ」は同値フィルタの le／ge の対に ``{cost_of: d}`` を書く
  （「同値フィルタは le/ge の対に {cost_of: ...}」の教訓。
  ``total_cost_le: {cost_of: d}`` は dm26rp3-019 の先例）。
- 破壊したカードは ``destroy`` マクロの ``as: d`` で束縛する
  （マクロは単一 op への展開のため残り引数が move に渡る。
  move の ``as`` は移動後の新しい参照を束縛する）。
- 「墓地に置いた時」は逐次形の ``op: if`` ＋ ``exists: {ref: d, zone: graveyard}``
  で表す（ref＋zone の併記は第169弾の「そのカードが墓地にあれば」パターン。
  置換で墓地に行かなければ探索は起きない）。呪文に後続の効果が無いため、
  遅延誘発（sst_spell は本体の後に登録され本体中の破壊を見ない）との
  観測上の差はない。
- 山札からの探索は ``play_free``（``zone: deck``。dmex15-b096
  ベイビー・バースの先例）＋ ``shuffle``。``may`` で全体を任意化する。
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

FORM_1595 = {
    "id": "T1595", "name": "破壊と誕生の神殿型",
    "types": ["spell"], "civs": ["fire", "nature"],
    "cost": 6, "mana": 1,
    "text": ("パワー5000以下の相手のクリーチャーを１体破壊する。相手がそのクリーチャーを"
             "墓地に置いた時、自分の山札を見る。その中から、墓地に置かれた相手のクリーチャーと"
             "コストが同じクリーチャーを１体選び、バトルゾーンに出してもよい。その後、"
             "山札をシャッフルする。"),
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"], "power_le": 5000},
                    "count": 1},
         "as": "d"},
        {"op": "if",
         "cond": {"exists": {"ref": "d", "zone": "graveyard"}},
         "then": [
             {"op": "may",
              "body": [
                  {"op": "play_free",
                   "select": {"zone": "deck", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "cost_le": {"cost_of": "d"},
                                         "cost_ge": {"cost_of": "d"}},
                              "count": 1}},
                  {"op": "shuffle", "player": "you"}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot665_parse_and_skeleton():
    d = find(PROTO, "T1595")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1595
    parse_card(d, TABLES)


def test_pilot665_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1595)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot665_invalid_forms():
    bad = copy.deepcopy(FORM_1595)
    bad["spell"][1]["cond"]["exists"]["zone"] = "narnia"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.bz_tops(p)]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, p1_bz):
    """ターン1に T1595 を唱える。
    p1_bz == ["T001"]（コスト2・パワー2000）: 破壊→墓地→探索で T211
    （コスト2）が出る。T1004（コスト7）は探索の選択肢に出ない。
    p1_bz == ["T1004"]（パワー13000）: 破壊対象が無く、may も出ない。
    照合点は自分のターン1の攻撃決定（唱えた直後）。
    """
    e = setup(rules,
              {"hand": ["T1595"], "mana": ["T342"] * 5 + ["T362"],
               "bz": ["T001"], "deck": ["T1004", "T211", "T001"],
               "shield": ["T001"] * 5},
              {"bz": list(p1_bz), "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"cast": False, "saw_may": False, "picked": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if not st["cast"] and "play:T1595" in keys:
                e.answer([keys.index("play:T1595")])
                st["cast"] = True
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
        elif kind == "yes_no":
            # may（探索するかどうか）。1回だけのはず
            assert not st["saw_may"], "may が2回出た"
            st["saw_may"] = True
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            # 山札からの探索: 選択肢は隠れた札なので key は "deck" ばかり。
            # cid 経由で defn を見る。T211 だけが選択肢にある（T1004 は出ない）
            defns = [e.s.cards[o["cid"]].defn for o in d["options"]]
            assert "T1004" not in defns, \
                f"コスト7の T1004 が探索の選択肢にある: {defns}"
            hit = [i for i, dn in enumerate(defns) if dn == "T211"]
            assert hit, f"T211 が探索の選択肢に無い: {defns}"
            e.answer([hit[0]])
            st["picked"] = True
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and st["cast"] and not st["checked"]:
                if p1_bz == ["T001"]:
                    assert st["saw_may"], "may が出ていない"
                    assert st["picked"], "探索で T211 を選んでいない"
                    assert "T211" in _defns(e, "bz", 0), _defns(e, "bz", 0)
                    assert "T001" in _defns(e, "graveyard", 1), \
                        _defns(e, "graveyard", 1)
                    assert "T211" not in _defns(e, "deck", 0), \
                        _defns(e, "deck", 0)
                else:
                    assert not st["saw_may"], "対象が無いのに may が出た"
                    assert not st["picked"], "対象が無いのに探索が起きた"
                    assert _defns(e, "bz", 1) == ["T1004"], _defns(e, "bz", 1)
                    assert _defns(e, "graveyard", 1) == [], \
                        _defns(e, "graveyard", 1)
                st["checked"] = True
            if "pass" in keys:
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
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_destroy_then_search_same_cost(rules):
    """破壊→墓地→探索で同じコスト2の T211 が出る（コスト7は選べない）。"""
    st = _run(rules, ["T001"])
    assert st["cast"] and st["saw_may"] and st["picked"] and st["checked"]


def test_no_target_means_no_search(rules):
    """破壊対象が無いと may も探索も出ない。"""
    st = _run(rules, ["T1004"])
    assert st["cast"] and not st["saw_may"] and not st["picked"] and st["checked"]
