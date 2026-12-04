"""第603弾の実カード parse テスト: dmr04-007
ミセス・アクア（same_cost_condition、pure 1件。
同名別刷りなし）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（同コストで手札に加える／異コストで順序を
決めて山札の上に戻す）。
proto 側の検証は test_vocab_pilot603.py。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
CID = "dmr04-007"

TEXT = ("このクリーチャーが攻撃する時、自分の"
        "山札の上から３枚を見る。それがすべて"
        "同じコストであれば、すべてのプレイヤーに"
        "見せてから自分の手札に加えてもよい。"
        "同じコストでなければ、好きな順序で"
        "山札の上に戻す。")

FORM = {
    "id": CID, "name": "ミセス・アクア",
    "types": ["creature"], "civs": ["water"], "cost": 3,
    "power": 3000, "races": ["リキッド・ピープル", "ハンター"],
    "mana": 1, "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 3, "look": True,
                         "count": "all"},
              "as": "pile"},
             {"op": "if",
              "cond": {"cmp": [{"distinct_cost_count":
                                {"ref": "pile"}}, "==", 1]},
              "then": [
                  {"op": "may",
                   "body": [
                       {"op": "choose",
                        "select": {"ref": "pile",
                                   "count": "all"},
                        "as": "shown", "reveal": True},
                       {"op": "move",
                        "select": {"ref": "shown",
                                   "count": "all"},
                        "to": "hand", "reason": "return"}]}],
              "else": [
                  {"op": "move",
                   "select": {"ref": "pile", "count": "all"},
                   "to": "deck", "position": "top",
                   "order": "choose", "reason": "return"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmr04_007_form():
    d = find(CONV, CID)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)
    assert "aliases" not in d["source"]


def test_dmr04_007_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name, CID) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _deck_top(e, n=3):
    return [e.s.cards[c].defn for c in e.zlist("deck", 0)[:n]]


def _attack_once(rules, deck):
    e = setup(rules,
              {"bz": [CID], "deck": deck,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_order = False
    for _ in range(200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_shields":
            break
        if d["kind"] == "attack" and d["player"] == 0 \
                and f"attack:{CID}:player" in keys:
            e.answer([keys.index(f"attack:{CID}:player")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "order_cards":
            saw_order = True
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return e, saw_order


def test_dmr04_007_same_cost_take_into_hand(rules):
    """実カード: 上3枚がすべて同コストなら手札に加わる。"""
    e, _ = _attack_once(rules, ["T004", "T004", "T004"])
    assert _defns(e, "hand", 0).count("T004") == 3


def test_dmr04_007_distinct_costs_return(rules):
    """実カード対照: コストがすべて異なれば順序の諮問が
    出て、3枚は山札の上に戻る。"""
    e, saw_order = _attack_once(rules, ["T004", "T001", "T009"])
    assert saw_order
    assert sorted(_deck_top(e)) == ["T001", "T004", "T009"]
    assert _defns(e, "hand", 0) == []
