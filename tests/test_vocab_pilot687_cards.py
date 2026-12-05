# -*- coding: utf-8 -*-
"""第687弾の実カード側: dmrp01-008《ブロック・キング》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（ターン1に
攻撃してタップさせると、相手の T009 はアンタップで出る。自分の
T001 のパワーは 9000。ブロック・キング自身は 7000 のまま）。
実挙動テストは submit による登録後に通る（full_rules は
converted.yaml から読むため）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dmrp01-008", "name": "ブロック・キング",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 7000, "mana": 1,
    "races": ["ビートジョッキー", "スペシャルズ"],
    "keywords": ["double_breaker"],
    "text": ("W・ブレイカーこのクリーチャーがアンタップしていれば、相手の"
             "クリーチャーはタップしてバトルゾーンに出る。このクリーチャーが"
             "タップしていれば、自分の他のクリーチャーのパワーを+7000する。"),
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "opp",
                     "filter": {"types": ["creature"]}},
         "if": {"tapped": False},
         "mod": {"grant": ["enters_tapped"]}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you", "other": True,
                     "filter": {"types": ["creature"]}},
         "if": {"tapped": True},
         "mod": {"power": 7000}},
    ],
    "source": {"official": "dmrp01-008", "review": "pending"},
}


def _bz_cid(e, p, defn):
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn)


def _drive(e, plan, stop, limit=1200):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        if stop(e):
            return d
        plan(d, [o["key"] for o in d["options"]])
        if stop(e):
            return d
    raise AssertionError("plan never stopped")


def _generic(d, keys, e):
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "block" and "no_block" in keys:
        e.answer([keys.index("no_block")])
    elif d["kind"] == "choose_breaker":
        e.answer([max(range(len(keys)),
                      key=lambda i: int(keys[i].split(":")[1]))])
    elif d["kind"] == "choose_shields":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def test_pilot687_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot687_cards_tapped_opponent_enters_untapped():
    """実カード: ターン1にブロック・キングでプレイヤー攻撃してタップ
    させると、相手の T009 はアンタップで出る。自分の T001 は 9000。
    ブロック・キング自身は 7000 のまま。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmrp01-008", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T005"], "hand": ["T009"], "mana": ["T009"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"attacked": False, "played": False}

    def plan(d, keys):
        if d["kind"] == "attack" and d.get("player") == 0 \
                and not state["attacked"] \
                and "attack:dmrp01-008:player" in keys:
            e.answer([keys.index("attack:dmrp01-008:player")])
            state["attacked"] = True
            return
        if d["kind"] == "main" and d.get("player") == 1 \
                and not state["played"] and "play:T009" in keys:
            e.answer([keys.index("play:T009")])
            state["played"] = True
            return
        _generic(d, keys, e)

    def stop(e):
        return any(e.s.cards[c].defn == "T009" for c in e.zlist("bz", 1))

    _drive(e, plan, stop)
    assert e.s.cards[_bz_cid(e, 1, "T009")].tapped is False
    assert e.s.cards[_bz_cid(e, 0, "dmrp01-008")].tapped is True
    assert e.chars_ro(_bz_cid(e, 0, "T001"))["power"] == 9000
    assert e.chars_ro(_bz_cid(e, 0, "dmrp01-008"))["power"] == 7000
