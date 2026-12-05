# -*- coding: utf-8 -*-
"""第672弾の実カードテスト: dm26ex2-pr005《轟䡛合体 ゴルギーオージャー》
（cost_reduction_per_base_card）。

実カードでプロト T1605 と同じ挙動（進化元に含まれるカード数に応じた
コスト軽減・下限2、CIP のマナ置き、マッハファイター、攻撃時10枚以上で
勝利）になることを確かめる。同名別刷りは dm25ex3-rp2s07 /
dm25ex3-rp2sec08 / dm25rp2-s07 / dm25rp2-sec08 / dm26ex2-pr005cho
（by_product で同名を確認済み）で、source.aliases として畳み込まれている。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_005 = {
    "id": "dm26ex2-pr005", "name": "轟䡛合体 ゴルギーオージャー",
    "types": ["creature"], "civs": ["light", "water", "nature"],
    "cost": 9, "power": 14500,
    "races": ["メカ・デル・ディネロ", "スーパーカー・ドラゴン"], "mana": 1,
    "neo": True,
    "evolve_from": {"civs": ["light", "water", "nature"]},
    "keywords": ["blocker", "triple_breaker", "g_neo"],
    "evo_base_reduce": {"amount": 2, "per": "base_cards", "min": 2},
    "text": ("このクリーチャーの召喚コストを、進化元に含まれるカード１枚につき２少なくする。ただしコストは２以下にならない。\n"
             "G-NEO進化：光、水、または自然のクリーチャー１体の上に置いてもよい。\n"
             "ブロッカーマッハファイターT・ブレイカー\n"
             "このクリーチャーが出た時、このクリーチャーに含まれるカードの枚数まで、自分の山札の上からマナゾーンに置く。その後、カードを３枚まで自分のマナゾーンから手札に戻す。\n"
             "このクリーチャーが攻撃する時、このクリーチャーに含まれるカードが10枚以上あれば、自分はゲームに勝つ。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"allow": [{"action": "attack_creature",
                                        "other": {"tapped": False}}]},
                     "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": {"sum": [{"count": {"under_of": "self"}},
                                              1]}},
              "to": "mana", "reason": "put"},
             {"op": "move",
              "select": {"zone": "mana", "owner": "you",
                         "count": 3, "up_to": True},
              "to": "hand", "reason": "return"}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "if": {"cmp": [{"sum": [{"count": {"under_of": "self"}}, 1]},
                      ">=", 10]},
         "effect": [{"op": "win", "player": "you"}]},
    ],
}

NEO = "dm26ex2-pr005"
BASE = "T1601"  # 進化元（光・メカ・ゴッド）
WATER = "T1606"  # 水マナ役
DUMMY = "T001"  # 自然マナ役・下敷き・相手クリーチャー役


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _bz_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _stack(e, top, unders):
    e.s.cards[top].under = list(unders)
    for u in unders:
        e.s.cards[u].top_of = top


def _p1():
    return {"bz": [DUMMY], "mana": [DUMMY] * 5, "deck": [DUMMY],
            "shield": [DUMMY] * 5}


def _run(rules, mode):
    if mode == "cost1" or mode == "mach":
        p0 = {"hand": [NEO], "mana": [BASE] * 3 + [WATER] * 2 + [DUMMY] * 2,
              "bz": [BASE], "deck": [DUMMY], "shield": [DUMMY] * 5}
        n_under = 0
    elif mode == "cost3":
        p0 = {"hand": [NEO], "mana": [BASE, WATER, DUMMY],
              "bz": [BASE, DUMMY, DUMMY], "deck": [DUMMY],
              "shield": [DUMMY] * 5}
        n_under = 2
    else:  # win10
        p0 = {"hand": [NEO], "mana": [BASE] * 3 + [WATER] * 2 + [DUMMY] * 2,
              "bz": [BASE] + [DUMMY] * 8, "deck": [DUMMY],
              "shield": [DUMMY] * 5}
        n_under = 0
    e = setup(rules, p0, _p1(), filler="T001", deck_size=20)
    if n_under:
        base = _bz_cid(e, 0, BASE)
        unders = [c for c in e.bz_tops(0)
                  if e.s.cards[c].defn == DUMMY]
        _stack(e, base, unders)
    st = {"evolved": False, "stacked": False, "attacked": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        if d is None:
            if mode == "win10":
                assert e.s.result is not None, "ゲームが終わっていない"
                assert e.s.result["winner"] == 0, e.s.result
                st["checked"] = True
                return st
            raise AssertionError("ゲームが途中で終わった")
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1 and e.s.turn == 2:
            assert st["evolved"], "dm26ex2-pr005 を進化させていない"
            neo = _bz_cid(e, 0, NEO)
            if mode == "cost1":
                assert len(e.s.cards[neo].under) == 1
                mana = e.zlist("mana", 0)
                assert len(mana) == 9, _defns(e, "mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 7
                assert len(e.zlist("deck", 0)) == 19
                assert _defns(e, "hand", 0) == []
            elif mode == "cost3":
                assert len(e.s.cards[neo].under) == 3
                mana = e.zlist("mana", 0)
                assert len(mana) == 7, _defns(e, "mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 3
                assert len(e.zlist("deck", 0)) == 17
            else:  # mach
                assert DUMMY in _defns(e, "graveyard", 1), \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                assert len(e.s.cards[neo].under) == 1
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode == "win10" and st["evolved"] and not st["stacked"]:
                neo = _bz_cid(e, 0, NEO)
                unders = [c for c in e.bz_tops(0)
                          if e.s.cards[c].defn == DUMMY]
                assert len(unders) == 8, _bz_defns(e, 0)
                _stack(e, neo, unders)
                st["stacked"] = True
            if not st["evolved"] and f"play:{NEO}:neo" in keys:
                e.answer([keys.index(f"play:{NEO}:neo")])
                st["evolved"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_evo_source":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if mode in ("mach", "win10") and not st["attacked"]:
                hit = [i for i, k in enumerate(keys)
                       if k.startswith(f"attack:{NEO}:")
                       and not k.endswith(":player")]
                assert hit, keys
                e.answer([hit[0]])
                st["attacked"] = True
                continue
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d["min"])))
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


def test_pilot672_cards_parse():
    assert parse_card(FORM_005, TABLES) is not None


def test_pilot672_cards_cost_one_card_base(rules):
    st = _run(rules, "cost1")
    assert st["evolved"] and st["checked"]


def test_pilot672_cards_cost_three_card_base(rules):
    st = _run(rules, "cost3")
    assert st["evolved"] and st["checked"]


def test_pilot672_cards_cost_floor(rules):
    e = setup(rules,
              {"hand": [NEO], "mana": [BASE, WATER, DUMMY],
               "bz": [BASE, DUMMY, DUMMY, DUMMY], "deck": [DUMMY],
               "shield": [DUMMY] * 5},
              _p1(), filler="T001", deck_size=20)
    base = _bz_cid(e, 0, BASE)
    unders = [c for c in e.bz_tops(0) if e.s.cards[c].defn == DUMMY]
    _stack(e, base, unders)
    hand_cid = next(c for c in e.zlist("hand", 0)
                    if e.s.cards[c].defn == NEO)
    d = e.cdef(hand_cid).face(None)
    assert e._evo_base_reduced(hand_cid, None, d, None, 0,
                               chosen=[base]) == 2
    assert e._evo_base_reduced(hand_cid, None, d, None, 0) == 2


def test_pilot672_cards_mach_fighter_entry_turn(rules):
    st = _run(rules, "mach")
    assert st["evolved"] and st["attacked"] and st["checked"]


def test_pilot672_cards_attack_win_at_ten_cards(rules):
    st = _run(rules, "win10")
    assert st["evolved"] and st["attacked"] and st["checked"]
