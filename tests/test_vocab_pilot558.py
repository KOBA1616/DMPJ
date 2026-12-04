"""語彙パイロット第558弾: discard_equal_to_drawn_count（引いた枚数と
同じ数を相手が選んで捨てる）。

新規語彙は足さない: 「自分がカードを引いた時」は誘発
when {event: draw, player: you}（dmr22-008 マルヴァーツの
「相手が引いた時」と対の確立形）。ドローは1枚ずつイベント化される
ため、引いた枚数ぶん誘発が積まれ、各解決で相手が1枚選んで捨てれば
合計が「引いた枚数と同じ数」になる。「リンクしていて」は
if {cmp: [link_count: self, >=, 2]}（第550弾・dmc58-001 の確立形）。
「相手は選んで捨てる」は discard {select: {zone: hand, owner: opp,
chooser: opp, count: 1}}（opp_self_discard パターンの確立形）。
- T1468 カイカイ型: dm24-021 外道神カイカイと同形。
- T1469 キキ型: リンク相手（左G・リンク、能力なし）。
- T1470 試験用ドロー呪文: カードを2枚引く。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1468 = ("相手が呪文を唱えた時、カードを１枚引いてもよい。\n"
             "G・リンク《試験左ゴッド》の右横\n"
             "このクリーチャーがリンクしていて、自分がカードを引いた時、"
             "引いた枚数と同じ数の手札を相手は選んで捨てる。")

FORM_1468 = {
    "id": "T1468", "name": "T1468 カイカイ型",
    "types": ["creature"], "civs": ["darkness"], "cost": 5,
    "power": 4000, "races": ["ゴッド"],
    "mana": 1, "keywords": ["right_g_link"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast", "player": "opp"},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
        {"kind": "trigger",
         "when": {"event": "draw", "player": "you"},
         "if": {"cmp": [{"link_count": "self"}, ">=", 2]},
         "effect": [{"op": "discard",
                     "select": {"zone": "hand", "owner": "opp",
                                "chooser": "opp", "count": 1}}]},
    ],
    "text": TEXT_1468,
}

FORM_1469 = {
    "id": "T1469", "name": "T1469 キキ型",
    "types": ["creature"], "civs": ["darkness"], "cost": 4,
    "power": 3000, "races": ["ゴッド"],
    "mana": 1, "keywords": ["left_g_link"],
    "text": "左G・リンク",
}

FORM_1470 = {
    "id": "T1470", "name": "T1470 試験用ドロー呪文",
    "types": ["spell"], "civs": ["darkness"], "cost": 2,
    "mana": 1, "text": "カードを２枚引く。",
    "spell": [{"op": "draw", "count": 2}],
}


def test_pilot558_parse_and_skeleton():
    for form in (FORM_1468, FORM_1469, FORM_1470):
        d = find(PROTO, form["id"])
        assert {k: v for k, v in d.items() if k != "source"} == form
        parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _setup_stage(rules):
    return setup(rules, {"bz": ["T1469"],
                         "hand": ["T1468", "T1470"],
                         "mana": ["T1468", "T001", "T001", "T001", "T001",
                                  "T1468", "T001"],
                         "shield": ["T001"] * 5},
                 {"hand": ["T001"] * 4, "shield": ["T001"] * 5})


def _run(e, link, want_discards):
    """召喚→（リンク）→ドロー呪文までを通しで駆動する。
    戻り値: (召喚できたか, 唱えられたか, 相手の捨て札決定の回数)。
    マナ支払いは、後で唱える闇呪文のために闇マナを1枚残す組み合わせを
    選ぶ（ゴッドの支払いでは T1468 を1枚だけ含む集合、呪文の支払いでは
    T1468 を含む集合）。"""
    played = False
    cast = False
    discards = 0
    payments = 0
    for _ in range(300):
        if want_discards and cast \
                and _defns(e, "graveyard", 1)["T001"] >= want_discards:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_unlink":
            e.answer([keys.index("done")])
        elif d["kind"] == "choose_link_target":
            if link:
                e.answer([next(i for i, k in enumerate(keys)
                               if k.startswith("bz:T1469"))])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            payments += 1
            if payments == 1:   # ゴッド（コスト5）: T1468 を1枚だけ使う
                idx = next(i for i, k in enumerate(keys)
                           if k.count("T1468") == 1)
            else:               # 呪文（コスト2）: T1468 を含む集合を使う
                idx = next(i for i, k in enumerate(keys) if "T1468" in k)
            e.answer([idx])
        elif d["kind"] == "main" and not played and "play:T1468" in keys:
            e.answer([keys.index("play:T1468")])
            played = True
        elif d["kind"] == "main" and played and not cast \
                and "play:T1470" in keys:
            e.answer([keys.index("play:T1470")])
            cast = True
        elif d["kind"] == "choose_cards" and d["player"] == 1:
            discards += 1
            e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")])
        elif cast and d["kind"] == "attack":
            break               # 呪文解決後のメイン終了で打ち切る
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d["min"])))
    return played, cast, discards


def test_pilot558_linked_draw_makes_opponent_discard(rules):
    """リンク中に2枚引くと、相手は2枚選んで捨てる。"""
    e = _setup_stage(rules)
    played, cast, discards = _run(e, link=True, want_discards=2)
    assert played and cast
    kai = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1468")
    assert e.s.cards[kai].link != 0
    assert discards == 2
    assert len(e.zlist("hand", 0)) == 2        # 引いた2枚
    assert _defns(e, "graveyard", 0)["T1470"] == 1
    assert len(e.zlist("hand", 1)) == 2        # 4−2
    assert _defns(e, "graveyard", 1)["T001"] == 2


def test_pilot558_unlinked_no_discard(rules):
    """リンクしていなければ、引いても相手は捨てない。"""
    e = _setup_stage(rules)
    played, cast, discards = _run(e, link=False, want_discards=0)
    assert played and cast
    kai = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1468")
    assert e.s.cards[kai].link == 0
    assert discards == 0
    assert len(e.zlist("hand", 0)) == 2        # 引いた2枚
    assert len(e.zlist("hand", 1)) == 4        # 相手は捨てていない
    assert _defns(e, "graveyard", 1)["T001"] == 0
