# -*- coding: utf-8 -*-
"""第674弾の実カードテスト: dm24sp1-004《海龍神クリスド》（cast_cost_restriction）。

実カードでプロト T1608 と同じ挙動（自分のドラゴンが出た時に5枚まで引く、
相手は手札の枚数より小さいコストの呪文を唱えられない）になることを確かめる。
同名別刷りは dmex18-s05（by_product で同名・同文を確認済み）で、source.aliases
として畳み込まれている。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_004 = {
    "id": "dm24sp1-004", "name": "海龍神クリスド",
    "types": ["creature"], "civs": ["water"],
    "cost": 10, "power": 15000, "mana": 1,
    "races": ["ファイブ・オリジン・ドラゴン"],
    "keywords": ["triple_breaker"],
    "text": ("ジャストダイバー（このクリーチャーが出た時、次の自分のターンのはじめまで、"
             "このクリーチャーは相手に選ばれず、攻撃されない）\n"
             "T・ブレイカー\n"
             "自分のドラゴンが出た時、カードを５枚まで引く。\n"
             "相手は、自分の手札の枚数より小さいコストの呪文を唱えられない。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"deny": ["be_chosen", "be_attacked"]},
                     "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you", "filter": {"race_has": "ドラゴン"}}},
         "effect": [{"op": "repeat", "times": 5,
                     "body": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]}]},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "opp",
                     "filter": {"types": ["spell"],
                                "cost_le": {"sum": [{"count": {"zone": "hand", "owner": "opp"}}, -1]}}},
         "mod": {"deny": ["cast"]}},
    ],
    "source": {"official": "dm24sp1-004", "review": "pending",
               "aliases": ["dmex18-s05"]},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _answer_default(e, d):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] in ("yes_no", "may"):
        e.answer([keys.index("yes") if "yes" in keys else 0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def drive(e, stop_at_play=None, max_steps=400):
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done"
        keys = [o["key"] for o in d["options"]]
        if stop_at_play and d["kind"] == "main" and stop_at_play in keys:
            e.answer([keys.index(stop_at_play)])
            return "played"
        _answer_default(e, d)
    raise AssertionError("drive did not settle")


def drive_until(e, pred, max_steps=100):
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        if pred(d):
            return d
        _answer_default(e, d)
    raise AssertionError("condition never met")


def _find(e, defn, zone="bz", p=0):
    return [c for c in e.zlist(zone, p) if e.s.cards[c].defn == defn]


def _cid(e, player, defn, zone="hand"):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn and e.s.cards[c].controller == player)


def test_pilot674_cards_parse():
    assert parse_card(FORM_004, TABLES) is not None


def test_pilot674_cards_dragon_draw(rules):
    """実カード: 自分が出た時に5枚まで引く（全部引く場合）。"""
    e = setup(rules, {"hand": ["dm24sp1-004"], "mana": ["T003"] * 10}, {})
    assert drive(e, "play:dm24sp1-004") == "played"
    drive_until(e, lambda d: d["player"] == 1)
    assert len(e.zlist("hand", 0)) == 5


def test_pilot674_cards_cast_restriction(rules):
    """実カード: 相手は手札の枚数より小さいコストの呪文を唱えられない。"""
    e = setup(rules, {"bz": ["dm24sp1-004"]}, {"hand": ["T003", "T001", "T001"]})
    assert not e.permits(_cid(e, 1, "T003"), "cast")    # コスト2 < 手札3
    e = setup(rules, {"bz": ["dm24sp1-004"]}, {"hand": ["T003", "T001"]})
    assert e.permits(_cid(e, 1, "T003"), "cast")         # コスト2 == 手札2（境界・可）
    e = setup(rules, {"bz": ["dm24sp1-004"]},
              {"hand": ["T003", "T001", "T001", "T001", "T001"], "mana": ["T003"] * 2})
    drive_until(e, lambda d: d["player"] == 1)
    assert "play:T003" not in [o["key"] for o in e._play_options(1)]
