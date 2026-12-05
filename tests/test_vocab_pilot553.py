"""語彙パイロット第553弾: count_cards_drawn_this_turn。

《ギガブランド》dm12-010 型: 「相手プレイヤーは、カードを２枚以上引いた
ターンの終わりに、自分自身の手札をすべて捨てる。」
- 誘発は when {event: turn_end}＋ if {cmp: [{drew: {owner: opp}}, ">=", 2]}
  （drew は第142弾の履歴式。「引いたターンの終わり」＝どちらのターンでも
  ターン終了時に相手の引いた枚数で判定する）
- 全捨ては choose count: all で全手札を束ね move reason: discard
  （dm23bd7-046 の確立形）
- 相手に引かせる側は op draw の player: opp（既存）。
本弾は新規語彙なし・エンジン変更なしの drift 解消。
"""
import os
from collections import Counter
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find as _find_in  # noqa: E402

TABLES = load_tables()

FORM_T1461 = {
    "id": "T1461", "name": "T1461 ギガブランド型",
    "types": ["creature"], "civs": ["darkness"], "cost": 6, "power": 3000,
    "races": ["キマイラ"], "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"cmp": [{"drew": {"owner": "opp"}}, ">=", 2]},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp", "count": "all"},
              "as": "d"},
             {"op": "move",
              "select": {"ref": "d", "count": "all"},
              "to": "graveyard", "reason": "discard"}]}],
    "text": "相手プレイヤーは、カードを２枚以上引いたターンの終わりに、自分自身の手札をすべて捨てる。",
}

FORM_T1462 = {
    "id": "T1462", "name": "試験用ドロー呪文",
    "types": ["spell"], "civs": ["water"], "cost": 3, "mana": 1,
    "spell": [{"op": "draw", "count": 2}],
    "text": "カードを２枚引く。",
}

FORM_T1463 = {
    "id": "T1463", "name": "試験用相手ドロー呪文",
    "types": ["spell"], "civs": ["water"], "cost": 3, "mana": 1,
    "spell": [{"op": "draw", "player": "opp", "count": 2}],
    "text": "相手はカードを２枚引く。",
}


def _find(pid):
    return _find_in(PROTO, pid)


def test_pilot553_parse_and_skeleton(rules):
    for pid, form in [("T1461", FORM_T1461), ("T1462", FORM_T1462),
                      ("T1463", FORM_T1463)]:
        d = _find(pid)
        assert d is not None, pid
        assert {k: v for k, v in d.items() if k != "source"} == form, pid
        parse_card(d, TABLES)


def _hand(e, p):
    return len(e.zlist("hand", p))


def _grave(e, p):
    return len(e.zlist("graveyard", p))


def _drive(e, stop, plays=()):
    """汎用ドライバ: plays にあるキーを main で優先し、残りは pass/min。
    stop(e, d) が真になったら止める。"""
    plays = set(plays)
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if stop(e, d):
            break
        keys = [o["key"] for o in d["options"]]
        hit = next((k for k in plays if k in keys), None)
        if d["kind"] == "main" and hit is not None:
            e.answer([keys.index(hit)])
            plays.discard(hit)
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_pilot553_opponent_draws_own_turn_discards(rules):
    """相手ターン: 相手がターン引き（1）＋呪文で2枚引くと（計3枚）、
    そのターンの終わりに相手は手札をすべて捨てる。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1461"], "deck": ["T001"] * 20,
               "shield": ["T001"]},
        "p1": {"hand": ["T1462", "T001", "T001"],
               "mana": ["T003"] * 3,
               "deck": ["T001"] * 20, "shield": ["T001"] * 5},
        "seed": 587})
    def stop(e, d):
        # P1 のターン（turn 2）が終わり、P0 の2ターン目（turn 3）の
        # charge 決定が来たら止める。
        return (d["kind"] == "charge" and d["player"] == 0
                and e.s.turn >= 3)

    _drive(e, stop, plays=["play:T1462"])
    # P1 手札: 初期3＋ターン引き1−唱えた1＋引いた2＝5枚 → 全捨て。
    # 墓地: 捨てた5枚＋唱えた呪文1枚＝6枚。
    assert _hand(e, 1) == 0
    assert _grave(e, 1) == 6


def test_pilot553_opponent_draws_one_no_discard(rules):
    """対照: 相手がターン引き1枚だけなら捨てない。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1461"], "deck": ["T001"] * 20,
               "shield": ["T001"]},
        "p1": {"hand": ["T001", "T001"], "mana": ["T003"] * 3,
               "deck": ["T001"] * 20, "shield": ["T001"] * 5},
        "seed": 588})
    def stop(e, d):
        return (d["kind"] == "charge" and d["player"] == 0
                and e.s.turn >= 3)

    _drive(e, stop)
    assert _hand(e, 1) == 3          # 初期2＋ターン引き1
    assert _grave(e, 1) == 0


def test_pilot553_opponent_draws_on_my_turn_discards(rules):
    """自分のターン: 自分が相手に2枚引かせると、自分のターンの終わりに
    相手は手札をすべて捨てる（「引いたターンの終わり」はどちらの
    ターンでもよい）。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1461"], "hand": ["T1463"], "mana": ["T003"] * 3,
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"hand": ["T001", "T001"],
               "deck": ["T001"] * 20, "shield": ["T001"] * 5},
        "seed": 589})

    def stop(e, d):
        return d["kind"] == "charge" and d["player"] == 1

    _drive(e, stop, plays=["play:T1463"])
    # P1 手札: 初期2＋引かされた2＝4枚 → 全捨て（墓地4枚）。
    # P1 のターン引きは捨てた後なので墓地の数は変わらない。
    assert _grave(e, 1) == 4
