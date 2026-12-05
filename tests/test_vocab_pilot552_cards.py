"""語彙パイロット第552弾の実カード parse テスト（ラウンド586で登録）。

entered_count_with_filter 家族:
- dm23ex2-038 魔神頂上 ”密愛流”9th / 「パーフェクト！パーフェクト!!」:
  クリーチャー面はシンパシー（火）＋「各ターン、はじめて攻撃する時、
  このターン中に自分の火のクリーチャーを５体以上出していれば、自分の
  クリーチャーをすべてアンタップする」（first_time 誘発＋ entered の
  filter 数え＋ untap all）。呪文面は partial の既存形。
実挙動は proto の役（T1459 火のクリーチャー、T005 先行攻撃役）で固定する。
"""
import os
from collections import Counter
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_038 = {
    "id": "dm23ex2-038",
    "name": "魔神頂上 ”密愛流”9th / 「パーフェクト！パーフェクト!!」",
    "faces": [
        {"name": "魔神頂上 ”密愛流”9th",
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
                              "count": "all"}}]}]},
        {"name": "「パーフェクト！パーフェクト!!」",
         "types": ["spell"], "civs": ["water"], "cost": 8,
         "mana": 1, "keywords": ["s_trigger"],
         "spell": [
             {"op": "if",
              "cond": {"cmp": [{"count": {"zone": "graveyard", "owner": "you",
                                          "filter": {"types": ["spell"]}}},
                               ">=", 4]},
              "then": [{"op": "move",
                        "select": {"zone": "bz", "owner": "opp",
                                   "filter": {"types": ["creature"]},
                                   "count": {"upto": 4}},
                        "to": "hand", "reason": "return"}],
              "else": [{"op": "move",
                        "select": {"zone": "bz", "owner": "opp",
                                   "filter": {"types": ["creature"]},
                                   "count": {"upto": 2}},
                        "to": "hand", "reason": "return"}]}]},
    ],
    "text": ("魔神頂上 ”密愛流”9th: シンパシー：火のクリーチャー"
             "（自分の火のクリーチャー１体につき、このクリーチャーの"
             "召喚コストを１少なくする。ただしコストは０以下にはならない）\n"
             "各ターン、このクリーチャーがはじめて攻撃する時、このターン中に"
             "自分の火のクリーチャーを５体以上出していれば、自分の"
             "クリーチャーをすべてアンタップする。\n"
             "スピードアタッカー\n"
             "W・ブレイカー ／ 「パーフェクト！パーフェクト!!」: S・トリガー\n"
             "相手のクリーチャーを２体まで選ぶ。または自分の墓地に呪文が"
             "４枚以上あれば相手のクリーチャーを４体まで選ぶ。選ばれた"
             "クリーチャーを相手の手札に戻す。"),
}


def test_038_parse_and_skeleton():
    d = find(CONV, "dm23ex2-038")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_038
    parse_card(d, TABLES)


def _cid_of(e, defn, player=0):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def test_038_real_card_untap_all(rules=None):
    """実カード: 火のクリーチャーを5体出したターンに実カードが
    はじめて攻撃すると、先に攻撃した T005 と実カード自身がアンタップする。"""
    e = scenario.build(full_rules(), {
        "p0": {"bz": ["dm23ex2-038", "T005"], "hand": ["T1459"] * 5,
               "mana": ["T1459"] * 9 + ["T1460"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": 586})
    played = 0
    attacked = []
    want = ["attack:T005:player", "attack:dm23ex2-038:player"]
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1459" in keys and played < 5:
            e.answer([keys.index("play:T1459")])
            played += 1
        elif d["kind"] == "attack":
            nxt = next((k for k in want if k in keys and k not in attacked),
                       None)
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
    assert played == 5
    assert attacked == want
    assert not e.s.cards[_cid_of(e, "T005")].tapped
    assert not e.s.cards[_cid_of(e, "dm23ex2-038")].tapped
    assert Counter(e.s.cards[c].defn
                   for c in e.zlist("bz", 0))["T1459"] == 5
