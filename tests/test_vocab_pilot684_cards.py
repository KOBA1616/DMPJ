# -*- coding: utf-8 -*-
"""第684弾の実カード側: dm23ex2-051《ロスト・チョイス》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（pay_cost の
シールド依存、モードAの全捨て、モードBの残し以外ブレイク）。同名別刷りなし。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm23ex2-051", "name": "ロスト・チョイス",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 8, "mana": 1,
    "text": ("この呪文を唱えるコストは、自分のシールドの数が５より少ない分だけ少なくなる。\n"
             "次のうちいずれか１つを選ぶ。\n"
             "▶相手は自身の手札をすべて捨てる。\n"
             "▶自分のシールド１つにつき、相手は自身のシールドを１つ選ぶ。こうして選ばれなかった相手のシールドをすべてブレイクする。"),
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"max": [0, {"sum": [5, {"mul": [-1, {"count": {"zone": "shield", "owner": "you"}}]}]}]}}}},
    ],
    "spell": [
        {"op": "modal",
         "modes": [
             [{"op": "discard",
               "select": {"zone": "hand", "owner": "opp", "count": "all"}}],
             [{"op": "choose",
               "select": {"zone": "shield", "owner": "opp",
                          "count": {"count": {"zone": "shield", "owner": "you"}},
                          "chooser": "opp"},
               "as": "keep"},
              {"op": "break", "player": "opp",
               "count": {"count": {"zone": "shield", "owner": "opp",
                                   "exclude": {"ref": "keep"}}}}],
         ]},
    ],
    "source": {"official": "dm23ex2-051", "review": "pending"},
}


def _drive(e, stop, casts=None, mode=None, limit=800):
    casts = list(casts or [])
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and casts:
            want = f"play:{casts[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                casts.pop(0)
                if stop(e):
                    return
                continue
        if kind == "choose_mode":
            assert mode is not None, "mode を指定すること"
            e.answer([mode])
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


def test_pilot684_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot684_cards_pay_cost_by_shields():
    rules = full_rules()
    for n, want in ((5, 8), (3, 6), (0, 3)):
        e = setup(rules,
                  {"hand": ["dm23ex2-051"], "shield": ["T001"] * n},
                  {"shield": ["T001"] * 5},
                  filler="T003", deck_size=20)
        cid = next(c for c in e.zlist("hand", 0)
                   if e.s.cards[c].defn == "dm23ex2-051")
        assert e.chars_ro(cid)["pay_cost"] == want


def test_pilot684_cards_mode_discard_all():
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm23ex2-051"], "mana": ["T082"] * 8,
               "shield": ["T001"] * 5},
              {"hand": ["T003", "T003"], "shield": ["T001"] * 5},
              filler="T003", deck_size=20)
    _drive(e, lambda e: len(e.zlist("graveyard", 1)) == 2,
           casts=["dm23ex2-051"], mode=0)
    assert len(e.zlist("hand", 1)) == 1  # 捨てた2枚＋ターン開始ドロー1枚
    assert len(e.zlist("graveyard", 1)) == 2
    assert len(e.zlist("graveyard", 0)) == 1


def test_pilot684_cards_mode_break_unkept():
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm23ex2-051"], "mana": ["T082"] * 6,
               "shield": ["T001"] * 3},
              {"shield": ["T001"] * 5},
              filler="T003", deck_size=20)
    _drive(e, lambda e: len(e.zlist("shield", 1)) == 3,
           casts=["dm23ex2-051"], mode=1)
    assert len(e.zlist("shield", 1)) == 3
    assert len(e.zlist("hand", 1)) == 3  # ブレイクされた2枚＋相手ターン開始ドロー1枚
    assert len(e.zlist("graveyard", 0)) == 1
