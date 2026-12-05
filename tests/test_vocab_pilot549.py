"""語彙パイロット第549弾: キーワード「ダブル・フリーズ」の新設。

freeze の2体版。keywords.yaml に double_freeze パターンを追加し
（choose の count: 2, up_to: true が差分）、card.schema.json を再生成した。
- T1454 ダブル・フリーズ型: dm37-019 海王聖霊ウナ・アラーナと同形
  （tap_entry ＋ W・ブレイカー併記）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import answer, setup  # noqa: E402

TABLES = load_tables()

FORM_1454 = {
    "id": "T1454", "name": "T1454 ダブル・フリーズ型",
    "types": ["creature"], "civs": ["light", "water"], "cost": 7,
    "power": 6500,
    "races": ["ポセイディア・ドラゴン", "エンジェル・コマンド"],
    "mana": 1, "keywords": ["double_breaker", "double_freeze"],
    "tap_entry": True,
    "text": "マナゾーンに置く時、このカードはタップして置く。\n"
            "ダブル・フリーズ（このクリーチャーが相手プレイヤーを攻撃して"
            "ブロックされなかった時、バトルゾーンにある相手のクリーチャーを"
            "２体まで選び、タップしてもよい。そのクリーチャーは、次の相手の"
            "ターンのはじめにアンタップされない）\nW・ブレイカー",
}


def test_pilot549_parse_and_skeleton():
    d = find(PROTO, "T1454")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1454
    parse_card(d, TABLES)


def _drive_freeze(e, targets, may_yes=True, limit=200):
    """攻撃→（ブロック決定があれば）ブロックなし→ダブル・フリーズの
    諮問に答える。"""
    answer(e, "attack", "attack:T1454:player")
    for _ in range(limit):
        if all(e.s.cards[c].tapped for c in targets):
            return
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes" if may_yes else "no")])
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") in targets]
            e.answer(idx)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def _advance_until(e, pred, n=400):
    """pred(決定) が真になる決定を保留したまま止まる。"""
    for _ in range(n):
        d = e.advance()
        if d is None:
            return
        if pred(d):
            return
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def _opp_bz(e):
    return [c for c in e.zlist("bz", 1) if e.s.cards[c].controller == 1]


def test_pilot549_double_freeze_taps_two(rules):
    """ブロックされなかった攻撃で相手2体をタップし、次の相手ターン開始時も
    アンタップされない（その次の開始時にはアンタップされる）。"""
    e = setup(rules, {"bz": ["T1454"]}, {"bz": ["T001", "T002"]})
    targets = _opp_bz(e)
    assert len(targets) == 2
    _drive_freeze(e, targets)
    assert all(e.s.cards[c].tapped for c in targets)
    turn_f = e.s.turn   # フリーズ解決時点（相手ターンに入っている場合もある）
    # 相手の最初のターン開始時ではアンタップされない: 相手ターンが終わって
    # 自分の次のターンの charge 決定に来てもまだタップしている
    _advance_until(e, lambda d: d["kind"] == "charge" and d["player"] == 0
                   and e.s.turn > turn_f)
    assert all(e.s.cards[c].tapped for c in targets)
    # その次の相手ターン開始時にはアンタップされる
    _advance_until(e, lambda d: d["kind"] == "charge" and d["player"] == 1
                   and e.s.turn > turn_f + 1)
    assert all(not e.s.cards[c].tapped for c in targets)


def test_pilot549_double_freeze_decline(rules):
    """may を断れば何もタップされない。"""
    e = setup(rules, {"bz": ["T1454"]}, {"bz": ["T001", "T002"]})
    targets = _opp_bz(e)
    _drive_freeze(e, targets, may_yes=False)
    turn = e.s.turn
    _advance_until(e, lambda d: d["kind"] == "charge" and d["player"] == 1
                   and e.s.turn > turn)
    assert all(not e.s.cards[c].tapped for c in targets)
