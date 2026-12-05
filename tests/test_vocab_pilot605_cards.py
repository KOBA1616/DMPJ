"""第605弾の実カード parse テスト: dmr15-s04
熱血龍 三代目DソウルB（triple_sympathy、pure 1件。
同名別刷りなし）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（火のドラゴン2体で軽減して召喚し、自分が出た時の
誘発で相手クリーチャーとバトルする）。
proto 側の検証は test_vocab_pilot605.py。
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
CID = "dmr15-s04"

TEXT = ("トリプル・シンパシー：火のドラゴン"
        "（このクリーチャーを召喚する時支払う"
        "コストは、バトルゾーンにある自分の"
        "火のドラゴン１体につき３少なくなる。"
        "ただしコストは１より少なくならない）"
        "このクリーチャーまたは自分の他の"
        "ドラゴンをバトルゾーンに出した時、"
        "バトルゾーンにある相手のクリーチャーを"
        "１体選んでもよい。選んだクリーチャーと"
        "そのドラゴンをバトルさせる。T・ブレイカー")

FORM = {
    "id": CID, "name": "熱血龍 三代目DソウルB",
    "types": ["creature"], "civs": ["fire"], "cost": 12,
    "power": 13000, "races": ["ガイアール・コマンド・ドラゴン"],
    "mana": 1, "keywords": ["triple_breaker"], "text": TEXT,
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
    return full_rules()


def test_dmr15_s04_form():
    d = find(CONV, CID)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)
    assert "aliases" not in d["source"]


def test_dmr15_s04_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name, CID) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_dmr15_s04_sympathy_and_self_entry_battle(rules):
    """実カード: 火のドラゴン2体で 12-6=6 になり召喚でき、
    出た時の誘発で相手の T001 とバトルして破壊する。"""
    e = setup(rules,
              {"hand": [CID],
               "mana": ["T005"] + ["T001"] * 5,
               "bz": ["T064", "T064"], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = saw_may = False
    for _ in range(300):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "attack" and d["player"] == 0:
            break
        if not played and d["kind"] == "main" \
                and d["player"] == 0 and f"play:{CID}" in keys:
            e.answer([keys.index(f"play:{CID}")])
            played = True
        elif d["kind"] == "yes_no":
            saw_may = True
            e.answer([keys.index("yes")])
        elif d["kind"] == "choose_cards":
            idx = [j for j, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T001"]
            e.answer(idx[:1] if idx else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played and saw_may
    assert CID in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 1) == ["T001"]
