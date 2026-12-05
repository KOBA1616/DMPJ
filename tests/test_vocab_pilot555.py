"""語彙パイロット第555弾: attack_count_this_turn_condition
（そのターンにクリーチャーが攻撃した回数の条件）。

《轟速 ジャッカー》dm25ex3-014 型:
「自分のターンの終わりに、このターン、クリーチャーが２回以上攻撃して
いれば、このクリーチャーを自分の墓地からタップして出してもよい。」
- 墓地ゾーンで機能する誘発: kind: trigger ＋ zone: graveyard
  （zone: mana の第554弾・zone: hand の第548弾と同基盤）
- 「自分のターンの終わりに」: when {event: turn_end, player: you}
  （第548弾の確立形）
- 「２回以上攻撃していれば」: 履歴式 turn_count {kind: attack,
  owner: you} >= 2（第554弾で確立。ターン終了時はそのターンの
  攻撃がすべて記録済み）
- 「タップして出す」: may ＋ move {select: {ref: self}, to: bz,
  reason: put, tapped: true}（move の tapped フラグは既存）
本弾は新規語彙なし・エンジン変更なしの drift 解消。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find as _find_in  # noqa: E402

TABLES = load_tables()

FORM_T1465 = {
    "id": "T1465", "name": "T1465 ジャッカー型",
    "types": ["creature"], "civs": ["darkness"], "cost": 2, "power": 1000,
    "races": ["ヒューマノイド", "フュージョナー"], "mana": 1,
    "keywords": ["slayer"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "mill", "owner": "you", "count": 1}]},
        {"kind": "trigger", "zone": "graveyard",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"cmp": [{"turn_count": {"kind": "attack", "owner": "you"}},
                        ">=", 2]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move", "select": {"ref": "self"},
                   "to": "bz", "reason": "put", "tapped": True}]}]},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["slayer"]}, "choukon": True}],
    "text": "このクリーチャーが出た時、自分の山札の上から１枚を墓地に置く。自分のターンの終わりに、このターン、クリーチャーが２回以上攻撃していれば、このクリーチャーを自分の墓地からタップして出してもよい。超魂X（スレイヤー付与）",
}


def test_pilot555_parse_and_skeleton(rules):
    d = _find_in(PROTO, "T1465")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1465
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _drive(e, attacks, may_log, answer_yes=True):
    """attacks の順に攻撃し、自分のターン終わりの may を記録する。
    P1 の最初の charge 決定で止める。"""
    want = list(attacks)
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack":
            nxt = next((k for k in want if k in keys), None)
            if nxt is not None:
                e.answer([keys.index(nxt)])
                want.remove(nxt)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            may_log.append(d)
            e.answer([keys.index("yes" if answer_yes else "no")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def _build(rules, seed):
    return scenario.build(rules, {
        "p0": {"bz": ["T005", "T007"], "graveyard": ["T1465"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": seed})


def test_pilot555_two_attacks_revives_tapped(rules):
    """2回攻撃するとターン終わりに may が提示され、了承すると
    墓地からタップして出る（出た時の mill も解決される）。"""
    e = _build(rules, 555)
    may_log = []
    _drive(e, ["attack:T005:player", "attack:T007:player"], may_log)
    assert len(may_log) == 1
    assert _defns(e, "bz", 0).get("T1465", 0) == 1
    assert _defns(e, "graveyard", 0).get("T1465", 0) == 0
    card = next(c for c in e.s.cards
                if c.defn == "T1465" and c.zone == "bz")
    assert card.tapped is True
    # 出た時: 山札の上1枚が墓地へ
    assert _defns(e, "graveyard", 0).get("T001", 0) == 1


def test_pilot555_one_attack_no_revive(rules):
    """対照: 1回しか攻撃していないと提示されず、墓地に残る。"""
    e = _build(rules, 556)
    may_log = []
    _drive(e, ["attack:T005:player"], may_log)
    assert may_log == []
    assert _defns(e, "graveyard", 0).get("T1465", 0) == 1
    assert _defns(e, "bz", 0).get("T1465", 0) == 0


def test_pilot555_decline_keeps_in_graveyard(rules):
    """対照: 2回攻撃しても may を断れば墓地に残る。"""
    e = _build(rules, 557)
    may_log = []
    _drive(e, ["attack:T005:player", "attack:T007:player"], may_log,
           answer_yes=False)
    assert len(may_log) == 1
    assert _defns(e, "graveyard", 0).get("T1465", 0) == 1
    assert _defns(e, "bz", 0).get("T1465", 0) == 0
