"""語彙パイロット第600弾: next_summon_cost_reduction
（「このターン中、次に自分のクリーチャーを召喚する時、
その召喚コストを１少なくしてもよい」を含むツインパクト、
pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 呪文面の次回召喚コスト軽減は dmex14-060 の確立形:
  may [modify {select: 手札のクリーチャー, mod:
  {cost_may: {amount: 1, min: 0, once: true}},
  duration: end_of_turn, dynamic: true}]（第91弾）。
  マッハファイター付与は delayed_trigger {when:
  {event: move, reason: summon, subject: {owner: you},
  to: bz}} で modify {allow: [attack_creature
  （other: {tapped: false}）]}（同カード・第50弾）。
- クリーチャー面のシンパシーは dm21-020 の確立形:
  static {zone: hand, affects: self, mod: {cost:
  {amount: -1, count: 自分のクリーチャーの selector},
  cost_min: 0}}（下限は原文どおり０）。
- 攻撃時に他のクリーチャー2体をタップして「すべての
  バトルに勝つ」は、候補が2体未満では使えないため
  cmp [count, ">=", 2] の if で全体をガードし、
  may [choose（other: true, count: 2）→ tap →
  if exists → modify {win_all_battles: true}
  （dmr09-050 の mod）] とする。
- T1520 スタジェム型/マッハ・ナックル型:
  dmrp09-011 と同形（ツインパクト。partial の faces は
  x/y のスタブのため両面とも公式値で構築）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1520 = (
    "T1520 スタジェム型: シンパシー：クリーチャー"
    "（このクリーチャーを召喚する時支払うコストは、"
    "バトルゾーンにある自分のクリーチャー１体につき"
    "１少なくなる。ただしコストは０以下にならない）"
    "W・ブレイカー（このクリーチャーはシールドを"
    "２つブレイクする）このクリーチャーが攻撃する時、"
    "自分の他のクリーチャーを２体、タップしてもよい。"
    "そうしたら、このターン、このクリーチャーは"
    "すべてのバトルに勝つ。／マッハ・ナックル型: "
    "このターン中、次に自分のクリーチャーを召喚する時、"
    "その召喚コストを１少なくしてもよい。ただし、"
    "コストは０以下にならない。このターン、その"
    "クリーチャーに「マッハファイター」を与える。"
    "（「マッハファイター」を持つクリーチャーは、"
    "バトルゾーンに出たターンの間、タップまたは"
    "アンタップしているクリーチャーを攻撃できる）")

_OTHERS = {"zone": "bz", "owner": "you",
           "filter": {"types": ["creature"], "tapped": False},
           "other": True}

FORM_1520 = {
    "id": "T1520", "name": "T1520 スタジェム型/マッハ・ナックル型",
    "faces": [
        {"name": "T1520 スタジェム型",
         "types": ["creature"], "civs": ["light"], "cost": 7,
         "power": 6500, "races": ["メタリカ"],
         "keywords": ["double_breaker"],
         "abilities": [
             {"kind": "static", "zone": "hand", "affects": "self",
              "mod": {"cost": {"amount": -1,
                               "count": {"zone": "bz", "owner": "you",
                                         "filter": {"types": ["creature"]}}},
                      "cost_min": 0}},
             {"kind": "trigger",
              "when": {"event": "attack", "subject": "self"},
              "effect": [
                  {"op": "if",
                   "cond": {"cmp": [{"count": dict(_OTHERS)}, ">=", 2]},
                   "then": [
                       {"op": "may",
                        "body": [
                            {"op": "choose",
                             "select": dict(_OTHERS, count=2),
                             "as": "t"},
                            {"op": "tap",
                             "select": {"ref": "t", "count": "all"}},
                            {"op": "if",
                             "cond": {"exists": {"ref": "t"}},
                             "then": [
                                 {"op": "modify",
                                  "select": {"ref": "self"},
                                  "mod": {"win_all_battles": True},
                                  "duration": "end_of_turn"}]}]}]}]}]},
        {"name": "マッハ・ナックル型",
         "types": ["spell"], "civs": ["nature"], "cost": 1,
         "spell": [
             {"op": "may",
              "body": [
                  {"op": "modify",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"types": ["creature"]}},
                   "mod": {"cost_may": {"amount": 1, "min": 0,
                                        "once": True}},
                   "duration": "end_of_turn", "dynamic": True}]},
             {"op": "delayed_trigger",
              "when": {"event": "move", "reason": "summon",
                       "subject": {"owner": "you"}, "to": "bz"},
              "effect": [
                  {"op": "modify",
                   "select": {"ref": "subject"},
                   "mod": {"allow": [{"action": "attack_creature",
                                      "other": {"tapped": False}}]},
                   "duration": "end_of_turn"}]}]}],
    "mana": 1, "text": TEXT_1520,
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot600_parse_and_skeleton():
    d = find(PROTO, "T1520")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1520
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _tapped(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p
                  and e.s.cards[c].tapped)


def _drive_to_opp_charge(rules, p0, p1, play_key):
    """play_key を自分の main で使い、相手の charge
    決定まで進めた局面を返す。"""
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    played = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            assert played
            return e
        if d["kind"] == "main" and d["player"] == 0 \
                and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot600_sympathy_reduces_cost_by_creature_count(rules):
    """シンパシー: 自分のクリーチャーが2体いれば
    コスト7→5。マナ5枚（光1枚を含む）で召喚できる。"""
    e = _drive_to_opp_charge(
        rules,
        {"hand": ["T1520"], "bz": ["T001", "T001"],
         "mana": ["T1520", "T001", "T001", "T001", "T001"],
         "shield": ["T001"] * 5},
        {"shield": ["T001"] * 5},
        "play:T1520:0")
    assert "T1520" in _defns(e, "bz", 0)
    assert len(_tapped(e, "mana", 0)) == 5


def test_pilot600_no_sympathy_no_summon(rules):
    """対照: クリーチャーがいなければコスト7のまま。
    マナ5枚では召喚の選択肢自体が出ない。"""
    e = setup(rules,
              {"hand": ["T1520"],
               "mana": ["T1520", "T001", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "main" and d["player"] == 0:
            assert "play:T1520:0" not in keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def _battle(rules, others, use_may):
    """相手の T1518（13000）が先に攻撃してタップし、
    次の自分のターンに T1520 で T1518 を攻撃する。
    攻撃誘発の may を use_may で答え、相手の2回目の
    charge 決定まで進めた局面と、may が提示された
    かどうかを返す。"""
    e = setup(rules,
              {"bz": ["T1520"] + others, "shield": ["T001"] * 5},
              {"bz": ["T1518"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    opp_attacked = self_attacked = False
    may_seen = False
    opp_charges = 0
    for _ in range(1200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            opp_charges += 1
            if opp_charges >= 2:
                assert opp_attacked and self_attacked
                return e, may_seen
        if d["kind"] == "attack" and d["player"] == 1 \
                and not opp_attacked \
                and "attack:T1518:player" in keys:
            e.answer([keys.index("attack:T1518:player")])
            opp_attacked = True
        elif d["kind"] == "attack" and d["player"] == 0 \
                and opp_attacked and not self_attacked \
                and "attack:T1520:T1518" in keys:
            e.answer([keys.index("attack:T1520:T1518")])
            self_attacked = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            may_seen = True
            e.answer([keys.index("yes" if use_may else "no")])
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T001"]
            assert idx, keys
            e.answer(idx)
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の2回目の charge に到達しなかった")


def test_pilot600_tap_two_others_wins_all_battles(rules):
    """他のクリーチャー2体をタップすると、パワー
    6500 の T1520 が 13000 の T1518 とのバトルに
    勝つ（タップした2体はタップ状態になる）。"""
    e, may_seen = _battle(rules, ["T001", "T001"], use_may=True)
    assert may_seen
    assert "T1518" in _defns(e, "graveyard", 1)
    assert "T1520" in _defns(e, "bz", 0)
    assert _tapped(e, "bz", 0).count("T001") == 2


def test_pilot600_decline_may_loses_battle(rules):
    """対照: タップしないことを選べば通常のバトルに
    なり、T1520 は破壊される。"""
    e, may_seen = _battle(rules, ["T001", "T001"], use_may=False)
    assert may_seen
    assert "T1520" in _defns(e, "graveyard", 0)
    assert "T1518" in _defns(e, "bz", 1)


def test_pilot600_guard_blocks_may_with_one_other(rules):
    """ガード: 他のクリーチャーが1体だけでは may
    自体が提示されず、バトルにも勝てない。"""
    e, may_seen = _battle(rules, ["T001"], use_may=True)
    assert not may_seen
    assert "T1520" in _defns(e, "graveyard", 0)
    assert "T1518" in _defns(e, "bz", 1)


def _spell_face(rules, accept):
    """呪文面を唱え、軽減の may を accept で答える。
    マナは2枚だけ: 呪文に1枚使えば、コスト2の
    T001 は軽減なしでは召喚できない。自分の攻撃
    決定まで進め、(局面, 攻撃決定のキー一覧) を返す。"""
    e = setup(rules,
              {"hand": ["T1520", "T001"],
               "mana": ["T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T1518"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cast = summoned = answered = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if summoned and d["kind"] == "attack" and d["player"] == 0:
            return e, keys
        if d["kind"] == "charge" and d["player"] == 1:
            assert cast and answered
            return e, []
        if d["kind"] == "main" and d["player"] == 0 \
                and not cast and "play:T1520:1" in keys:
            e.answer([keys.index("play:T1520:1")])
            cast = True
        elif d["kind"] == "main" and d["player"] == 0 \
                and cast and not summoned \
                and "play:T001" in keys:
            e.answer([keys.index("play:T001")])
            summoned = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes" if accept else "no")])
            answered = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("攻撃決定にも相手の charge にも到達しなかった")


def test_pilot600_spell_face_reduction_and_mach_fighter(rules):
    """呪文面: 軽減を受ければ残りマナ1枚でコスト2の
    T001 を召喚でき、その T001 は出たターンに
    アンタップしている T1518 を攻撃できる
    （マッハファイター）。"""
    e, keys = _spell_face(rules, accept=True)
    assert "T001" in _defns(e, "bz", 0)
    assert len(_tapped(e, "mana", 0)) == 2
    assert "attack:T001:T1518" in keys


def test_pilot600_spell_face_decline_no_summon(rules):
    """対照: 軽減を断れば残りマナ1枚ではコスト2の
    T001 を召喚できず、場に出ない。"""
    e, keys = _spell_face(rules, accept=False)
    assert "T001" not in _defns(e, "bz", 0)
    assert keys == []
