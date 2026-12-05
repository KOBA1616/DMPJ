"""語彙パイロット第552弾: entered_count_with_filter（このターン中に自分の
○のクリーチャーをN体以上出していれば）。

新規語彙は足さない: 式 entered は第515弾で filter 対応済み
（{owner, other?, filter?} で「このターンに出したクリーチャー」を特性で
絞って数える）。「各ターン、はじめて攻撃する時」は first_time 誘発
（dmr09-008 の登録先例）、自分のクリーチャーすべてのアンタップは
op untap {select: {zone: bz, owner: you, count: all}} の確立形。
- T1458 密愛流型: dm23ex2-038 のクリーチャー面と同形（シンパシー＋
  上記の誘発＋スピードアタッカー＋W・ブレイカー）。
- T1459 試験用ファイア・ビート: 火のクリーチャー役（出した数えの対象）。
- T1460 試験用ウォーター・ビート: 水のクリーチャー役（文明が違い
  数えの対象外であることの対照）。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1458 = ("シンパシー：火のクリーチャー（自分の火のクリーチャー１体につき、"
             "このクリーチャーの召喚コストを１少なくする。ただしコストは"
             "０以下にはならない）\n"
             "各ターン、このクリーチャーがはじめて攻撃する時、このターン中に"
             "自分の火のクリーチャーを５体以上出していれば、自分の"
             "クリーチャーをすべてアンタップする。\n"
             "スピードアタッカー\nW・ブレイカー")

FORM_1458 = {
    "id": "T1458", "name": "T1458 密愛流型",
    "types": ["creature"], "civs": ["fire"], "cost": 5,
    "power": 6000, "races": ["ビートジョッキー", "ワンダフォース"],
    "mana": 1, "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"civs": ["fire"],
                                               "types": ["creature"]}}},
                 "cost_min": 1}},
        {"kind": "trigger", "first_time": True,
         "when": {"event": "attack", "subject": "self"},
         "if": {"cmp": [{"entered": {"owner": "you",
                                     "filter": {"civs": ["fire"],
                                                "types": ["creature"]}}},
                        ">=", 5]},
         "effect": [
             {"op": "untap",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": "all"}}]},
    ],
    "text": TEXT_1458,
}

FORM_1459 = {
    "id": "T1459", "name": "試験用ファイア・ビート",
    "types": ["creature"], "civs": ["fire"], "cost": 2,
    "power": 1000, "races": ["ビートジョッキー"], "mana": 1, "text": "",
}

FORM_1460 = {
    "id": "T1460", "name": "試験用ウォーター・ビート",
    "types": ["creature"], "civs": ["water"], "cost": 2,
    "power": 1000, "races": ["ビートジョッキー"], "mana": 1, "text": "",
}


def test_pilot552_parse_and_skeleton():
    for form in (FORM_1458, FORM_1459, FORM_1460):
        d = find(PROTO, form["id"])
        assert {k: v for k, v in d.items() if k != "source"} == form
        parse_card(d, TABLES)


def _cid_of(e, defn, player=0):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def _play_and_attack(e, plays, attackers):
    """自分のターン: plays を全部出し、attackers の順に攻撃し、
    相手の charge 決定（ターン交代）まで進める。"""
    played = 0
    attacked = []
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            nxt = next((k for k in plays if k in keys), None)
            if nxt is not None and played < len(plays):
                e.answer([keys.index(nxt)])
                played += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "attack":
            nxt = next((k for k in attackers
                        if k in keys and k not in attacked), None)
            if nxt is not None:
                e.answer([keys.index(nxt)])
                attacked.append(nxt)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return played, attacked


def _setup_stage(rules, hand):
    return setup(
        rules,
        {"bz": ["T1458", "T005"], "hand": hand,
         "mana": ["T1459"] * 9 + ["T1460"],
         "deck": ["T001"] * 20, "shield": ["T001"]},
        {"shield": ["T001"] * 5, "deck": ["T001"] * 20})


def test_pilot552_untap_all_when_five_fire_entered(rules):
    """火のクリーチャーを5体出したターンに T1458 がはじめて攻撃すると、
    先に攻撃してタップした T005 と T1458 自身を含む自分のクリーチャー
    すべてがアンタップする。"""
    e = _setup_stage(rules, ["T1459"] * 5)
    played, attacked = _play_and_attack(
        e, ["play:T1459"] * 5, ["attack:T005:player", "attack:T1458:player"])
    assert played == 5
    assert attacked == ["attack:T005:player", "attack:T1458:player"]
    assert not e.s.cards[_cid_of(e, "T005")].tapped    # 攻撃後に戻った
    assert not e.s.cards[_cid_of(e, "T1458")].tapped  # 自身も対象
    assert Counter(e.s.cards[c].defn
                   for c in e.zlist("bz", 0))["T1459"] == 5


def test_pilot552_no_untap_when_only_four_fire(rules):
    """火4体＋水1体では火の数えが4にとどまり、誘発しない
    （T005 と T1458 はタップしたまま）。"""
    e = _setup_stage(rules, ["T1459"] * 4 + ["T1460"])
    played, attacked = _play_and_attack(
        e, ["play:T1459"] * 4 + ["play:T1460"],
        ["attack:T005:player", "attack:T1458:player"])
    assert played == 5
    assert attacked == ["attack:T005:player", "attack:T1458:player"]
    assert e.s.cards[_cid_of(e, "T005")].tapped
    assert e.s.cards[_cid_of(e, "T1458")].tapped
