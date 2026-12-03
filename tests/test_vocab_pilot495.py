"""語彙パイロット第495弾: power_set
（このターン、そのクリーチャーのパワーを
０にする、pure 2件全件）— ドリフト
（mod power_set: 0 の確立形＋ord の
初回攻撃誘発＋power_ge 閾値の no_leave）。

gap 名 power_set と partial の注記
「パワーを固定値にする処理を表す語彙が
無い」は古い記録で、部品はすべて確立済み:

- 「このターン、そのクリーチャーの
  パワーを０にする」は mod
  **power_set: 0**（第272弾。choose
  {zone: bz, owner: opp, count: 1,
  as: victim} → modify {select:
  {ref: victim}, mod: {power_set: 0},
  duration: end_of_turn} は第370弾・
  登録先例 dmrp11-zs01 と同形）。
  括弧書き「パワー０以下のクリーチャーは
  破壊される」は状況起因処理（703.4c）で
  エンジンが処理するため書かない。
- 「各ターン、相手のクリーチャーが
  はじめて攻撃する時」は trigger の
  when {event: attack, subject:
  {owner: opp, filter: {types:
  [creature]}}, ord: {kind: attack,
  eq: 1}}（登録済み dmr14-003 の先例）、
  対象は modify {select:
  {ref: event.subject}, mod:
  {power_set: 0}, duration: end_of_turn}。
- 「パワーが０以下の間離れない」は
  常在型 if {not: {power_ge: 1}}
  （power_ge は再入しない閾値パワーで
  評価される第3段・共通基盤）＋
  mod {no_leave: true}（第49弾）。

対象は pure 2件全件（同名・同能力の
レアリティ違い2版）:
- dm26rp3-or001 ∑龍（proto T1350 型、
  alias dm26rp3-sec001 は独立した
  rejects 行あり → alias 畳み込み1件）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測）。

センサス（rejects 1,785件）: pure
1,639件 / multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

TEXT_OR = ("スレイヤー（このクリーチャーがバトルする時、バトルの後、相手クリーチャーを破壊する）\n"
           "ワールド・ブレイカー（このクリーチャーは相手のシールドをすべてブレイクする）\n"
           "このクリーチャーが出た時または攻撃する時、相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーのパワーを０にする。（パワーが０以下のクリーチャーは破壊される）\n"
           "各ターン、相手のクリーチャーがはじめて攻撃する時、そのターン、そのクリーチャーのパワーを０にする。\n"
           "このクリーチャーは、パワーが０以下の間離れない。")
_SET_ZERO = [
    {"op": "choose",
     "select": {"zone": "bz", "owner": "opp",
                "filter": {"types": ["creature"]},
                "count": 1},
     "as": "victim"},
    {"op": "modify",
     "select": {"ref": "victim"},
     "mod": {"power_set": 0},
     "duration": "end_of_turn"}]

ABILITIES = [
    {"kind": "trigger",
     "when": {"event": "move", "to": "bz", "subject": "self"},
     "effect": copy.deepcopy(_SET_ZERO)},
    {"kind": "trigger",
     "when": {"event": "attack", "subject": "self"},
     "effect": copy.deepcopy(_SET_ZERO)},
    {"kind": "trigger",
     "when": {"event": "attack",
              "subject": {"owner": "opp",
                          "filter": {"types": ["creature"]}},
              "ord": {"kind": "attack", "eq": 1}},
     "effect": [
         {"op": "modify",
          "select": {"ref": "event.subject"},
          "mod": {"power_set": 0},
          "duration": "end_of_turn"}]},
    {"kind": "static", "affects": "self",
     "if": {"not": {"power_ge": 1}},
     "mod": {"no_leave": True}}]


def _form(cid, text):
    return {"id": cid, "name": "∑龍",
            "types": ["creature"], "civs": ["darkness"],
            "cost": 8, "power": 0,
            "races": ["マスター・ドラゴンZ", "ジョーカーズ"],
            "mana": 1, "text": text,
            "keywords": ["slayer", "world_breaker"],
            "abilities": copy.deepcopy(ABILITIES)}


FORM_OR = _form("dm26rp3-or001", TEXT_OR)
FORMS = {"dm26rp3-or001": FORM_OR}
PROTO_OF = {"dm26rp3-or001": "T1350"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _drive(e, play=None, attack=None, stop=None, limit=1200):
    played = False
    attacked = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif attack and not attacked and kind == "attack" \
                and f"attack:{attack}:player" in keys:
            e.answer([keys.index(f"attack:{attack}:player")])
            attacked = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


# ---------- parse / validation ----------

def test_pilot495_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot495_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot495_invalid_forms():
    bad = copy.deepcopy(FORM_OR)
    bad["abilities"][0]["effect"][1]["mod"]["power_set"] = "0"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_OR)
    bad["abilities"][3]["if"] = {"power_ge": "1"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot495_survives_at_power_zero(rules):
    """∑龍型: 印刷パワー0でも、パワーが
    0以下の間離れないため状況起因処理で
    破壊されず、相手の破壊呪文（T006、
    パワー4000以下を破壊）でも離れない。"""
    e = _build(rules,
               {"bz": ["T1350"], "deck": ["T001"] * 10},
               {"hand": ["T006"], "mana": ["T005"] * 3,
                "deck": ["T001"] * 15})
    _drive(e, play="T006",
           stop=lambda e: len(e.zlist("graveyard", 1)) > 0
           or e.s.turn > 2)
    assert any(e.s.cards[c].defn == "T1350"
               for c in e.zlist("bz", 0))
    assert not any(e.s.cards[c].defn == "T1350"
                   for c in e.zlist("graveyard", 0))


def test_pilot495_cip_sets_power_zero(rules):
    """∑龍型: 出た時、相手のクリーチャーを
    1体選びパワーを0にする→状況起因処理で
    破壊される。"""
    e = _build(rules,
               {"hand": ["T1350"], "mana": ["T047"] * 8,
                "deck": ["T001"] * 10},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive(e, play="T1350",
           stop=lambda e: any(
               e.s.cards[c].defn == "T001"
               for c in e.zlist("graveyard", 1)))
    assert any(e.s.cards[c].defn == "T1350"
               for c in e.zlist("bz", 0))
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("graveyard", 1))
    assert not any(e.s.cards[c].defn == "T001"
                   for c in e.zlist("bz", 1))


def test_pilot495_first_opponent_attack_sets_power_zero(rules):
    """∑龍型: 各ターン、相手のクリーチャーが
    はじめて攻撃する時、そのパワーを0に
    する→攻撃クリーチャーは破壊される。"""
    e = _build(rules,
               {"bz": ["T1350"], "deck": ["T001"] * 10},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    _drive(e, attack="T005",
           stop=lambda e: any(
               e.s.cards[c].defn == "T005"
               for c in e.zlist("graveyard", 1)))
    assert any(e.s.cards[c].defn == "T005"
               for c in e.zlist("graveyard", 1))
