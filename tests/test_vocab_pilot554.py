"""語彙パイロット第554弾: turn_attack_count（そのターンの攻撃回数条件）。

《黒魔誕ダーク・ジオス》dm25rp3-020 型:
「自分のクリーチャーが攻撃する時、そのターン２度目のクリーチャーの攻撃で、
自分の《黒魔誕ダーク・ジオス》がなければ、このクリーチャーを自分の
マナゾーンから出してもよい。」
- マナゾーンで機能する誘発: kind: trigger ＋ zone: mana（zone trigger 基盤）
- 攻撃側の主体: when {event: attack, subject: {owner: you}}
  （相手の攻撃を見る declare の subject: {owner: opp} と対の形）
- 「２度目の攻撃」: 履歴式 turn_count {kind: attack, owner: you} == 2
  （攻撃イベントの記録後に誘発条件を評価するため、現在の攻撃を含む）
- 「自分の同名がいなければ」: count {zone: bz, owner: you,
  filter: {name: <同名>}} == 0
- 出す処理: may ＋ move {select: {ref: self}, to: bz, reason: put}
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

FORM_T1464 = {
    "id": "T1464", "name": "T1464 ダーク・ジオス型",
    "types": ["creature"], "civs": ["nature"], "cost": 5, "power": 5000,
    "races": ["デーモン・コマンド"], "mana": 1, "keywords": ["g_strike"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                 "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "trigger", "zone": "mana",
         "when": {"event": "attack", "subject": {"owner": "you"}},
         "if": {"all": [
             {"cmp": [{"turn_count": {"kind": "attack", "owner": "you"}},
                      "==", 2]},
             {"cmp": [{"count": {"zone": "bz", "owner": "you",
                                 "filter": {"name": "T1464 ダーク・ジオス型"}}},
                      "==", 0]}]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move", "select": {"ref": "self"},
                   "to": "bz", "reason": "put"}]}]}],
    "text": "自分のクリーチャーが攻撃する時、そのターン２度目のクリーチャーの攻撃で、自分の《T1464 ダーク・ジオス型》がなければ、このクリーチャーを自分のマナゾーンから出してもよい。",
}


def test_pilot554_parse_and_skeleton(rules):
    d = _find_in(PROTO, "T1464")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1464
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _drive_attacks(e, attacks, may_log):
    """attacks の順に攻撃し、yes_no は yes（may_log に記録）。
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
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_pilot554_second_attack_puts_from_mana(rules):
    """2度目の攻撃で may が提示され、了承するとマナから場に出る。
    1度目の攻撃では提示されない。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T005", "T007"], "mana": ["T1464", "T001"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": 590})
    may_log = []
    _drive_attacks(e, ["attack:T005:player", "attack:T007:player"], may_log)
    assert len(may_log) == 1
    assert _defns(e, "bz", 0).get("T1464", 0) == 1
    assert _defns(e, "mana", 0).get("T1464", 0) == 0


def test_pilot554_first_attack_only_no_put(rules):
    """対照: 1度目の攻撃だけでは提示されず、マナに残る。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T005", "T007"], "mana": ["T1464", "T001"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": 591})
    may_log = []
    _drive_attacks(e, ["attack:T005:player"], may_log)
    assert may_log == []
    assert _defns(e, "mana", 0).get("T1464", 0) == 1
    assert _defns(e, "bz", 0).get("T1464", 0) == 0


def test_pilot554_same_name_in_bz_no_put(rules):
    """対照: 場に同名が既にいると、2度目の攻撃でも提示されない。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1464", "T005", "T007"], "mana": ["T1464", "T001"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": 592})
    may_log = []
    _drive_attacks(e, ["attack:T005:player", "attack:T007:player"], may_log)
    assert may_log == []
    assert _defns(e, "mana", 0).get("T1464", 0) == 1
    assert _defns(e, "bz", 0).get("T1464", 0) == 1
