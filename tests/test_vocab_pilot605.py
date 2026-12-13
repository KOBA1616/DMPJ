"""語彙パイロット第605弾: triple_sympathy
（文明＋種族フィルタのシンパシーと、出たドラゴンと
相手クリーチャーをバトルさせる誘発、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- トリプル・シンパシーは通常のシンパシーと同じ
  static（zone: hand）の cost 形で、count の
  filter に {types: [creature], civs: [fire],
  race_has: ドラゴン}、amount: -3、cost_min: 1
  （原文「１より少なくならない」。race_has の
  部分一致は第591弾の申し送りどおり）。
- 「このクリーチャーまたは自分の他のドラゴンを
  バトルゾーンに出した時」は trigger の when
  {event: move, to: bz, subject: {owner: you,
  filter: {race_has: ドラゴン}}}（subject フィルタ
  つき誘発は登録形に多数の先例がある）。
- 「相手のクリーチャーを１体選んでもよい。選んだ
  クリーチャーとそのドラゴンをバトルさせる」は
  may [choose {zone: bz, owner: opp, count: 1}
  as foe → force_battle {a: {ref: event.subject},
  b: {ref: foe}}]。
- T1525 三代目DソウルB型: dmr15-s04 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1525 = ("トリプル・シンパシー：火のドラゴン"
             "（このクリーチャーを召喚する時支払う"
             "コストは、バトルゾーンにある自分の"
             "火のドラゴン１体につき３少なくなる。"
             "ただしコストは１より少なくならない）"
             "このクリーチャーまたは自分の他の"
             "ドラゴンをバトルゾーンに出した時、"
             "バトルゾーンにある相手のクリーチャーを"
             "１体選んでもよい。選んだクリーチャーと"
             "そのドラゴンをバトルさせる。T・ブレイカー")

FORM_1525 = {
    "id": "T1525", "name": "T1525 三代目DソウルB型",
    "types": ["creature"], "civs": ["fire"], "cost": 12,
    "power": 13000, "races": ["ガイアール・コマンド・ドラゴン"],
    "mana": 1, "keywords": ["triple_breaker"], "text": TEXT_1525,
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -3,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"],
                                               "civs": ["fire"],
                                               "race_has": "ドラゴン"}}},
                 "cost_min": 1}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"race_has": "ドラゴン"}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"]},
                              "count": 1},
                   "as": "foe"},
                  {"op": "force_battle",
                   "a": {"ref": "event.subject"},
                   "b": {"ref": "foe"}}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot605_parse_and_skeleton():
    d = find(PROTO, "T1525")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1525
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_id, foe_defn=None, may_answer="yes",
           max_steps=300):
    """play_id を main で出し、誘発の may とバトル対象の
    選択に答え、次の自分の attack 決定まで進める。
    may が提示されたかどうかを返す。"""
    played = False
    saw_may = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "attack" and d["player"] == 0:
            break
        if not played and d["kind"] == "main" \
                and d["player"] == 0 and f"play:{play_id}" in keys:
            e.answer([keys.index(f"play:{play_id}")])
            played = True
        elif d["kind"] == "yes_no":
            saw_may = True
            e.answer([keys.index(may_answer)])
        elif d["kind"] == "choose_cards":
            idx = [j for j, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == foe_defn]
            e.answer(idx[:1] if idx else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    return saw_may


def test_pilot605_sympathy_and_self_entry_battle(rules):
    """火のドラゴン2体で 12-6=6 になり召喚でき、
    自分が出た時にも誘発して、選んだ相手クリーチャーと
    バトルして破壊する。"""
    e = setup(rules,
              {"hand": ["T1525"],
               "mana": ["T005"] + ["T001"] * 5,
               "bz": ["T064", "T064"], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive(e, "T1525", foe_defn="T001")
    assert saw_may
    assert "T1525" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 1) == ["T001"]


def test_pilot605_no_reduction_without_fire_dragon(rules):
    """対照: 自然のドラゴン（T065）では軽減されず、
    マナ6枚では召喚が提示されない。"""
    e = setup(rules,
              {"hand": ["T1525"],
               "mana": ["T005"] + ["T001"] * 5,
               "bz": ["T065", "T065"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(30):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            assert "play:T1525" not in keys
            return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("main decision never reached")


def test_pilot605_other_dragon_entry_triggers(rules):
    """場に T1525 がいる状態で他のドラゴン（T064）を
    出すと誘発し、そのドラゴンと相手クリーチャーを
    バトルさせる。ドラゴンでないカード（T001）を
    出しても誘発しない。"""
    e = setup(rules,
              {"hand": ["T064", "T001"],
               "mana": ["T005"] + ["T001"] * 6,
               "bz": ["T1525"], "shield": ["T001"] * 5},
              {"bz": ["T009", "T008"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive(e, "T064", foe_defn="T009")
    assert saw_may
    # T064（4000）が T009（1000）に勝ち、T009 は墓地へ
    assert "T009" in _defns(e, "graveyard", 1)
    # ドラゴンでない T001 を出す（次の自分の main まで進める）
    saw_may2 = _drive(e, "T001", foe_defn="T008")
    assert not saw_may2
    assert "T008" not in _defns(e, "graveyard", 1)
