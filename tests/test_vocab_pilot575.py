"""語彙パイロット第575弾: tap_event_count
（各ターン、このクリーチャーがはじめてまたは２度目にタップ
した時、アンタップする、pure 1件）。

新語彙 tap_by（履歴カウンタのクリーチャー単位の kind）を足す:
- events の _record_history の tap 分岐で、attack_by と同じ
  方式で hist:tap_by:{cid} を数え、レコードに
  ord {tap_by: n} を刻む（defs の TURN_COUNT_KINDS /
  ORD_KINDS と turn_count の ref 検証、selectors の
  _turn_count の ref 読みに tap_by を追加。Rust engine.rs の
  tap 分岐にも同内容を同期。再ビルドはしない）。
- 本体の形は trigger {when: {event: tap, subject: self,
  ord: {kind: tap_by, le: 2}}, effect: [untap {ref: self}]}
  （ord の le 比較は _match_when の確立。untap は登録先例形）。
- シンパシーは static {zone: hand, affects: self,
  mod: {cost: {amount: -1, count: {zone: bz, owner: you,
  filter: {races: [...]}}}, cost_min: 0}}（dm21-020 の確立形。
  cost_min は mod のキー）。
残っていた dmex09-003 は tap への ord 参照が無いため
見送られてきたが、attack_by の鏡像として最小の基盤追加で
正確に表せる。
- T1494 決闘者型: dmex09-003 と同形。
踏み台: T001（手札・マナ・盾）/ T1442（火マナ役）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1494 = ("シンパシー：ヒューマノイド、アウトレイジ、および"
             "ジョーカーズ（このクリーチャーの召喚コストは、"
             "バトルゾーンにある自分のヒューマノイド、アウトレイジ、"
             "またはジョーカーズ１体につき１少なくなる。ただし"
             "コストは０以下にならない）\n"
             "スピードアタッカー\n"
             "T・ブレイカー\n"
             "各ターン、このクリーチャーがはじめてまたは２度目に"
             "タップした時、アンタップする。")

FORM_1494 = {
    "id": "T1494", "name": "T1494 決闘者型",
    "types": ["creature"], "civs": ["fire"], "cost": 15,
    "power": 15000,
    "races": ["ヒューマノイド", "アウトレイジ", "ジョーカーズ"],
    "mana": 1, "keywords": ["speed_attacker", "triple_breaker"],
    "text": TEXT_1494,
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"races": [
                                        "ヒューマノイド",
                                        "アウトレイジ",
                                        "ジョーカーズ"]}}},
                 "cost_min": 0}},
        {"kind": "trigger",
         "when": {"event": "tap", "subject": "self",
                  "ord": {"kind": "tap_by", "le": 2}},
         "effect": [{"op": "untap", "select": {"ref": "self"}}]}],
}


def test_pilot575_parse_and_skeleton():
    d = find(PROTO, "T1494")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1494
    parse_card(d, TABLES)


def test_pilot575_invalid_forms():
    base = find(PROTO, "T1494")
    bad = copy.deepcopy(base)
    bad["abilities"] = [
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"cmp": [{"turn_count": {"kind": "tap_by",
                                         "owner": "you"}}, ">=", 1]},
         "effect": [{"op": "untap", "select": {"ref": "self"}}]}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(base)
    bad2["abilities"] = [
        {"kind": "trigger",
         "when": {"event": "tap", "subject": "self",
                  "ord": {"kind": "tap", "eq": 1}},
         "effect": [{"op": "untap", "select": {"ref": "self"}}]}]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _cid(e, defn, p=0):
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].controller == p
                and e.s.cards[c].defn == defn)


def _run(e, on_attack=None, plays=()):
    """相手の charge 決定（自分のターンが終わった直後）まで
    進める。charge は pass で回避し、マナの枚数を保つ。"""
    played = []
    attacks = 0
    first = True
    for _ in range(900):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return played, attacks
        first = False
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            hit = next((p for p in plays
                        if p not in played
                        and f"play:{p}" in keys), None)
            if hit is not None:
                e.answer([keys.index(f"play:{hit}")])
                played.append(hit)
                continue
            e.answer([keys.index("pass")])
        elif d["kind"] == "attack" and d["player"] == 0:
            if on_attack is not None and on_attack(attacks):
                e.answer([keys.index("attack:T1494:player")])
                attacks += 1
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot575_untaps_on_first_and_second_tap_only(rules):
    """攻撃でタップするたび、1度目と2度目はアンタップし、
    3度目はアンタップしない（同じターンに3回攻撃できるが、
    終わった時点でタップ状態のまま）。"""
    e = setup(rules,
              {"bz": ["T1494"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 10})
    cid = _cid(e, "T1494")
    tapped_before = []

    def on_attack(n):
        tapped_before.append(e.s.cards[cid].tapped)
        return n < 3

    _, attacks = _run(e, on_attack=on_attack)
    assert attacks == 3
    assert tapped_before == [False, False, False]
    assert e.s.cards[cid].tapped is True


def test_pilot575_sympathy_reduces_cost_per_creature(rules):
    """シンパシー: 自分の対象種族3体で 15−3＝12。12マナで
    召喚できる。"""
    e = setup(rules,
              {"hand": ["T1494"], "bz": ["T1494"] * 3,
               "mana": ["T1442"] + ["T001"] * 11,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played, _ = _run(e, plays=("T1494",))
    assert played == ["T1494"]
    assert _defns(e, "bz", 0).count("T1494") == 4


def test_pilot575_sympathy_not_enough_without_reduction(rules):
    """対照: 対象種族2体では 15−2＝13。11マナ（charge しても
    12）では召喚できない。"""
    e = setup(rules,
              {"hand": ["T1494"], "bz": ["T1494"] * 2,
               "mana": ["T1442"] + ["T001"] * 10,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played, _ = _run(e, plays=("T1494",))
    assert played == []
    assert _defns(e, "bz", 0).count("T1494") == 2
