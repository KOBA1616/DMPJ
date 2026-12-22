# -*- coding: utf-8 -*-
"""第665弾の実カードテスト: dmc66-022《破壊と誕生の神殿》（cost_eq_card_cost）。

実カードでプロト T1595 と同じ挙動（破壊→墓地→同じコストのクリーチャーを
山札から出す）になることを確かめる。別刷り dm11-s05 は alias として畳み込む。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_022 = {
    "id": "dmc66-022", "name": "破壊と誕生の神殿",
    "types": ["spell"], "civs": ["fire", "nature"],
    "cost": 6, "mana": 1,
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "パワー5000以下の相手のクリーチャーを１体破壊する。相手がそのクリーチャーを"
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

GUARDIAN = "dmc66-022"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.bz_tops(p)]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, p1_bz):
    """ターン1に dmc66-022 を唱える。
    p1_bz == ["T001"]: 破壊→墓地→探索で T211（コスト2）が出る。
    p1_bz == ["T1004"]: 破壊対象が無く、may も出ない。
    照合点は自分のターン1の攻撃決定（唱えた直後）。
    """
    e = setup(rules,
              {"hand": [GUARDIAN], "mana": ["T342"] * 5 + ["T362"],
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
            if not st["cast"] and f"play:{GUARDIAN}" in keys:
                e.answer([keys.index(f"play:{GUARDIAN}")])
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


def test_pilot665_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dmc66-022")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_022
    assert d["source"].get("aliases") == ["dm11-s05"], d["source"]
    parse_card(d, TABLES)


def test_pilot665_cards_destroy_then_search_same_cost(rules):
    """破壊→墓地→探索で同じコスト2の T211 が出る（コスト7は選べない）。"""
    st = _run(rules, ["T001"])
    assert st["cast"] and st["saw_may"] and st["picked"] and st["checked"]


def test_pilot665_cards_no_target_means_no_search(rules):
    """破壊対象が無いと may も探索も出ない。"""
    st = _run(rules, ["T1004"])
    assert st["cast"] and not st["saw_may"] and not st["picked"] and st["checked"]
