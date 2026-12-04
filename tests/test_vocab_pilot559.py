"""語彙パイロット第559弾: draw_until_count（N枚になるまで引く）。

新規語彙は足さない: 「５枚になるまで引く」のドロー枚数は差分の算術式
{sum: [5, {mul: [-1, {count: {zone: hand, owner: you}}]}]} で表す
（defs の検証コメントに明記された「2 - X」の確立形）。「手札が５枚
より少なければ」は if の cmp、「ハイパー面限定」は条件 {hyper: true}
を all で結ぶ（第545弾の min/max 追加以降に可能になった形で、
第405・415弾時点の「算術式が要るため見送り」を更新する）。
- T1471 フミビロム型: dm24ex3-rp1s03 楽識の夜 フミビロムと同形
  （partial の静的3件＋本弾の攻撃誘発）。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1471 = ("自分のターン中、自分の他のクリーチャーすべてに"
             "「パワード・ブレイカー」を与え、自分の手札１枚につき、"
             "それらのパワーを+1000する。\n"
             "ハイパー化：自分の他のクリーチャーを１体タップする。\n"
             "このクリーチャーが攻撃する時、自分の手札が５枚より"
             "少なければ、５枚になるまでカードを引いてもよい。")

FORM_1471 = {
    "id": "T1471", "name": "T1471 フミビロム型",
    "types": ["creature"], "civs": ["water"], "cost": 3,
    "power": 3000, "races": ["デーモン・コマンド", "超化獣"],
    "mana": 1, "hyper": True,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"power": 6000}, "if": {"hyper": True}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you", "other": True,
                     "filter": {"types": ["creature"]}},
         "mod": {"grant": ["powered_breaker"],
                 "power": {"amount": 1000,
                           "count": {"zone": "hand", "owner": "you"}}},
         "if": {"is_turn": "you"}},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["double_breaker"]}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "if": {"all": [{"hyper": True},
                        {"cmp": [{"count": {"zone": "hand",
                                            "owner": "you"}}, "<", 5]}]},
         "effect": [{"op": "may", "body": [
             {"op": "draw",
              "count": {"sum": [5, {"mul": [-1,
                                            {"count": {"zone": "hand",
                                                       "owner": "you"}}]}]}}]}]},
    ],
    "text": TEXT_1471,
}


def test_pilot559_parse_and_skeleton():
    d = find(PROTO, "T1471")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1471
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _attack_run(e, release):
    """（任意で）ハイパー解放してから T1471 で攻撃する。
    戻り値: (攻撃できたか, may 諮問の回数, 攻撃決定時点の手札, 同 山札)。"""
    may_count = 0
    attacked = False
    hand_atk = None
    deck_atk = None
    released = not release
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if release and not released and d["kind"] == "main" \
                and "hyper:T1471" in keys:
            e.answer([keys.index("hyper:T1471")])
            released = True
        elif d["kind"] == "attack" and not attacked \
                and "attack:T1471:player" in keys:
            hand_atk = len(e.zlist("hand", 0))
            deck_atk = len(e.zlist("deck", 0))
            e.answer([keys.index("attack:T1471:player")])
            attacked = True
        elif d["kind"] == "yes_no" and attacked:
            may_count += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if attacked and d["kind"] == "charge":
            break
    return attacked, may_count, hand_atk, deck_atk


def test_pilot559_hyper_attack_draws_until_five(rules):
    """ハイパー解放して攻撃すると、手札が5枚になるまで引く。"""
    e = setup(rules, {"bz": ["T1471", "T001"], "hand": ["T001"],
                      "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    attacked, may_count, hand_atk, deck_atk = _attack_run(e, release=True)
    assert attacked
    assert hand_atk == 1
    assert may_count == 1
    assert len(e.zlist("hand", 0)) == 5
    assert len(e.zlist("deck", 0)) == deck_atk - 4


def test_pilot559_no_draw_when_hand_full(rules):
    """手札が5枚あれば、ハイパー攻撃でも誘発しない。"""
    e = setup(rules, {"bz": ["T1471", "T001"], "hand": ["T001"] * 5,
                      "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    attacked, may_count, hand_atk, deck_atk = _attack_run(e, release=True)
    assert attacked
    assert hand_atk == 5
    assert may_count == 0
    assert len(e.zlist("hand", 0)) == 5
    assert len(e.zlist("deck", 0)) == deck_atk


def test_pilot559_no_draw_without_hyper(rules):
    """ハイパー解放しなければ、手札が少なくても誘発しない。"""
    e = setup(rules, {"bz": ["T1471", "T001"], "hand": ["T001"],
                      "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    attacked, may_count, hand_atk, deck_atk = _attack_run(e, release=False)
    assert attacked
    assert hand_atk == 1
    assert may_count == 0
    assert len(e.zlist("hand", 0)) == 1
    assert len(e.zlist("deck", 0)) == deck_atk
