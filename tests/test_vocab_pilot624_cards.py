"""第624弾 turn_draw_trigger の実カードテスト。
dm14-039《愛恋妖精ミルメル》の登録形照合と実挙動。プロトテスト
（tests/test_vocab_pilot624.py）とは別 invocation
で実行すること。登録形は提出形と一致（source 以外）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

TEXT_039 = ("プレイヤーがターンのはじめにカードを引いた時、そのプレイヤーは"
            "自分自身の手札を１枚、持ち主のマナゾーンに置いてもよい。\n"
            "このクリーチャーは、相手プレイヤーを攻撃できない。")

FORM_039 = {
    "id": "dm14-039", "name": "愛恋妖精ミルメル",
    "types": ["creature"], "civs": ["nature"],
    "cost": 1, "power": 1000, "races": ["スノーフェアリー"],
    "mana": 1, "text": TEXT_039,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "draw", "player": "you",
                  "turn_draw": True},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "mana_put",
                   "select": {"zone": "hand", "owner": "you",
                              "count": 1}}]}]},
        {"kind": "trigger",
         "when": {"event": "draw", "player": "opp",
                  "turn_draw": True},
         "effect": [
             {"op": "may", "player": "opp",
              "body": [
                  {"op": "mana_put",
                   "select": {"zone": "hand", "owner": "opp",
                              "count": 1}}]}]},
    ],
    "keywords": ["cannot_attack_player"],
}

MILMER = "dm14-039"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot624_cards_parse(rules):
    d = find(CONV, MILMER)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_039
    parse_card(d, TABLES)
    assert find(REAL_Y, MILMER) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, handler, turns=5, limit=4000):
    """handler(e, d) が True を返したらその判断は処理済み。
    それ以外は既定処理（第219弾の _drive と同形）。"""
    for _ in range(limit):
        if e.s.turn > turns:
            break
        d = e.advance()
        if d is None:
            break
        if handler(e, d):
            continue
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "charge":
            charge_keys = [k for k in keys if k != "pass"]
            if charge_keys:
                e.answer([keys.index(charge_keys[0])])
            else:
                e.answer([keys.index("pass")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def _may_handler(logs, accept):
    def h(e, d):
        if d["kind"] == "yes_no":
            logs.append((e.s.turn, d.get("player")))
            e.answer([0] if accept else [1])
            return True
        return False
    return h


def test_pilot624_cards_own_turn_draw_mana_put(rules):
    """実カードでも、自分のターンのドローで may が聞かれ、
    受けると引いたカードがマナに置かれる（ターン3）。"""
    logs = []
    e = setup(rules, {"bz": [MILMER], "hand": ["T001"]}, {},
              filler="T002")
    _drive(e, _may_handler(logs, True), turns=3)
    assert logs == [(2, 1), (3, 0), (4, 1)]
    assert _defns(e, "mana", 0) == ["T001", "T002"]
    assert _defns(e, "hand", 0) == []


def test_pilot624_cards_opponent_turn_draw_mana_put(rules):
    """実カードでも、相手のターンのドローで may が聞かれ、
    相手が受けると相手の手札が相手のマナに置かれる。"""
    logs = []
    e = setup(rules, {"bz": [MILMER], "hand": ["T001"]}, {},
              filler="T002")
    _drive(e, _may_handler(logs, True), turns=2)
    assert logs == [(2, 1), (3, 0)]
    assert _defns(e, "mana", 1) == ["T002"]


def test_pilot624_cards_decline(rules):
    """実カードでも、対照: may を断ればマナに置かれない。"""
    logs = []
    e = setup(rules, {"bz": [MILMER], "hand": ["T001"]}, {},
              filler="T002")
    _drive(e, _may_handler(logs, False), turns=2)
    assert logs == [(2, 1), (3, 0)]
    assert _defns(e, "mana", 0) == ["T001"]
    assert _defns(e, "hand", 0) == ["T002"]


def test_pilot624_cards_cannot_attack_player(rules):
    """実カードでも、相手プレイヤーへの攻撃選択肢が出ない。"""
    e = setup(rules, {"bz": [MILMER], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for c in e.bz_tops(0):
        e.s.cards[c].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    d = e.advance()
    assert d is not None and d["kind"] == "attack", d
    keys = [o["key"] for o in d["options"]]
    assert f"attack:{MILMER}:T001" in keys
    assert f"attack:{MILMER}:player" not in keys
