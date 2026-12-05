# -*- coding: utf-8 -*-
"""第678弾の実カード側: dm24ex3-rp1001《回帰の守護者タテフ・エール》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（ブレイク置換／
離脱シールド化）。踏み台は T710（相手の破壊呪文）を流用する。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm24ex3-rp1001", "name": "回帰の守護者タテフ・エール",
    "types": ["creature"], "civs": ["light"],
    "cost": 3, "power": 6500, "mana": 1,
    "races": ["ガーディアン"],
    "text": ("W・ブレイカー\n"
             "このクリーチャーがシールドをブレイクする時、かわりに自分の山札の上から１枚目をシールド化する。\n"
             "このクリーチャーが離れた時、自分の山札の上から１枚目をシールド化する。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "break", "subject": "self"},
         "instead": [{"op": "move",
                      "select": {"zone": "deck", "owner": "you", "from_top": 1},
                      "to": "shield", "reason": "charge"}]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "deck", "owner": "you", "from_top": 1},
                     "to": "shield", "reason": "charge"}]},
    ],
    "source": {"official": "dm24ex3-rp1001", "review": "pending",
               "aliases": ["dm24rp1-001"]},
}


def _drive(e, stop, choose=None, play=None, attack_with=None, attack_key=None,
           attacker=0, limit=800):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_cards" and choose is not None:
            ans = choose(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "main" and play is not None:
            ans = play(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "attack" and attack_with is not None and e.s.active == attacker:
            prefix = attack_key or f"attack:{attack_with}:"
            hit = next((i for i, k in enumerate(keys) if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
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


def _choose_defn(defn):
    def choose(e, d):
        idx = [i for i, o in enumerate(d["options"])
               if e.s.cards[o["cid"]].defn == defn]
        assert idx, f"{defn} が選択肢に無い"
        return idx[:1]
    return choose


def _play_once(key, turn):
    played = {"n": 0}

    def play(e, d):
        keys = [o["key"] for o in d["options"]]
        if key in keys and played["n"] == 0 and e.s.turn == turn:
            played["n"] += 1
            return [keys.index(key)]
        return None
    return play


def test_pilot678_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot678_cards_break_replaced_by_shield_charge():
    rules = full_rules()
    e = setup(rules, {"bz": ["dm24ex3-rp1001"]}, {})
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: len(e.zlist("shield", 0)) == 7,
           attack_with="dm24ex3-rp1001",
           attack_key="attack:dm24ex3-rp1001:player")
    assert len(e.zlist("shield", 0)) == 7
    assert len(e.zlist("shield", 1)) == 5
    assert len(e.zlist("deck", 0)) == deck_before - 2
    # 相手の手札はターン2開始のドロー1枚のみ。
    assert len(e.zlist("hand", 1)) == 1


def test_pilot678_cards_leave_shield_charges():
    rules = full_rules()
    e = setup(rules, {"bz": ["dm24ex3-rp1001"]},
              {"hand": ["T710"], "mana": ["T710"]})
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: len(e.zlist("shield", 0)) == 6,
           choose=_choose_defn("dm24ex3-rp1001"),
           play=_play_once("play:T710", 2))
    assert len(e.zlist("shield", 0)) == 6
    # 山札 -2 はシールド化1枚＋ターン3開始のドロー1枚。
    assert len(e.zlist("deck", 0)) == deck_before - 2
    assert any(e.s.cards[c].defn == "dm24ex3-rp1001"
               for c in e.zlist("graveyard", 0))
