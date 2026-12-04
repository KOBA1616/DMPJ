"""第600弾の実カード parse テスト: dmrp09-011
奇石 スタジェム/マッハ・ナックル
（next_summon_cost_reduction、pure 1件）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（シンパシー／攻撃誘発／呪文面の軽減と
マッハファイター）。proto 側の検証は
test_vocab_pilot600.py。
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
CID = "dmrp09-011"

TEXT = (
    "奇石 スタジェム: シンパシー：クリーチャー"
    "（このクリーチャーを召喚する時支払うコストは、"
    "バトルゾーンにある自分のクリーチャー１体につき"
    "１少なくなる。ただしコストは０以下にならない）"
    " / W・ブレイカー（このクリーチャーはシールドを"
    "２つブレイクする） / このクリーチャーが攻撃する時、"
    "自分の他のクリーチャーを２体、タップしてもよい。"
    "そうしたら、このターン、このクリーチャーは"
    "すべてのバトルに勝つ。 ／ マッハ・ナックル: "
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

FORM = {
    "id": CID, "name": "奇石 スタジェム/マッハ・ナックル",
    "faces": [
        {"name": "奇石 スタジェム",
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
        {"name": "マッハ・ナックル",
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
    "mana": 1, "text": TEXT,
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmrp09_011_form():
    d = find(CONV, CID)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_dmrp09_011_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name, CID) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_dmrp09_011_sympathy(rules):
    """実カード: 自分のクリーチャー2体でコスト7→5、
    マナ5枚（光は同カード）で召喚できる。"""
    e = setup(rules,
              {"hand": [CID], "bz": ["T001", "T001"],
               "mana": [CID, "T001", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            assert played
            break
        if d["kind"] == "main" and d["player"] == 0 \
                and f"play:{CID}:0" in keys:
            e.answer([keys.index(f"play:{CID}:0")])
            played = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert CID in _defns(e, "bz", 0)


def test_dmrp09_011_spell_face(rules):
    """実カード呪文面: 軽減を受ければ残りマナ1枚で
    コスト2の T001 を召喚でき、出たターンに
    アンタップしている T1518 を攻撃できる。"""
    e = setup(rules,
              {"hand": [CID, "T001"],
               "mana": ["T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T1518"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cast = summoned = answered = False
    attack_keys = None
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if summoned and d["kind"] == "attack" and d["player"] == 0:
            attack_keys = keys
            break
        if d["kind"] == "main" and d["player"] == 0 \
                and not cast and f"play:{CID}:1" in keys:
            e.answer([keys.index(f"play:{CID}:1")])
            cast = True
        elif d["kind"] == "main" and d["player"] == 0 \
                and cast and not summoned and "play:T001" in keys:
            e.answer([keys.index("play:T001")])
            summoned = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")])
            answered = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert cast and answered and summoned
    assert "T001" in _defns(e, "bz", 0)
    assert attack_keys is not None
    assert "attack:T001:T1518" in attack_keys
