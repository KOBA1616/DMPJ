# -*- coding: utf-8 -*-
"""第677弾の実カード側: dmx16-059《アクア・ジェスタールーペ》。

登録形 == 提出形の照合（FORM_059）と、実カードでの実挙動（連鎖／2体目ドロー）。
踏み台は proto の T1615/T1617 を流用する。連鎖はキーワード rensa の展開が
提供するため、FORM には2体目条項の誘発だけを書く（連鎖誘発を書くと重複する）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_059 = {
    "id": "dmx16-059", "name": "アクア・ジェスタールーペ",
    "types": ["creature"], "civs": ["water"],
    "cost": 4, "power": 2000, "mana": 1,
    "races": ["リキッド・ピープル"],
    "text": ("連鎖（このクリーチャーをバトルゾーンに出した時、自分の山札の上から１枚目を見る。"
             "そのカードが、このクリーチャーよりコストが小さいクリーチャーであれば、"
             "バトルゾーンに出してもよい）自分のターン中、このクリーチャーまたは自分の他の"
             "クリーチャーをバトルゾーンに出した時、それがそのターンに出した２体目の"
             "クリーチャーであれば、カードを１枚引いてもよい。"),
    "keywords": ["rensa"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you", "filter": {"types": ["creature"]}},
                  "ord": {"kind": "enter", "eq": 2}},
         "if": {"is_turn": "you"},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
    ],
    "source": {"official": "dmx16-059", "review": "pending",
               "aliases": ["dm36-049", "dmx12a-016"]},
}


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, p))


def _drive(e, stop, plays=(), limit=800):
    played = {"n": 0}
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main":
            nxt = next((k for k in plays if k in keys), None)
            if nxt is not None and played["n"] < len(plays):
                played["n"] += 1
                e.answer([keys.index(nxt)])
                if stop(e):
                    return
                continue
            if "pass" in keys:
                e.answer([keys.index("pass")])
                if stop(e):
                    return
                continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot677_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_059, load_tables()) is not None


def test_pilot677_cards_chain_puts_top_creature():
    rules = full_rules()
    e = setup(rules, {"hand": ["dmx16-059"], "mana": ["T1615"] * 4}, {})
    assert e.s.cards[e.zlist("deck", 0)[0]].defn == "T001"
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: _in_zone(e, "bz", 0, "T001"),
           plays=("play:dmx16-059",))
    assert _in_zone(e, "bz", 0, "T001")
    assert len(e.zlist("deck", 0)) == deck_before - 1


def test_pilot677_cards_second_entry_draws():
    """実カードが1体目、T1615 が2体目で1枚引く（連鎖で T001 も出る）。
    注意: T1617 を1体目に使うと T1617 自身の2体目条項も誘発して2枚引く
    （2枚の同名カードが場にあれば各々誘発するのが正しい挙動）のため、
    実カードを1体目にする。"""
    rules = full_rules()
    e = setup(rules, {"hand": ["dmx16-059", "T1615"],
                      "mana": ["T1615"] * 6}, {})
    _drive(e, lambda e: e.s.turn == 2,
           plays=("play:dmx16-059", "play:T1615"))
    assert _in_zone(e, "bz", 0, "dmx16-059")
    assert _in_zone(e, "bz", 0, "T1615")
    assert _in_zone(e, "bz", 0, "T001")
    assert len(e.zlist("hand", 0)) == 1  # 2枚出して1枚引いた
