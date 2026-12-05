# -*- coding: utf-8 -*-
"""第717弾・実カード側: dmr16g-012 原罪の悪魔龍 グルデムボウ(DMR16極 12/54)。

登録形: T1699 と同一の CIP 誘発1件（choose_name → reveal_until
count 5・limit 5 → hit を手札へ・rest を墓地へ）＋ keywords
[double_breaker]。text は公式行と完全一致。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONVERTED = "data/cards/converted.yaml"
CARD = "dmr16g-012"

FORM_001 = {
    "id": CARD,
    "name": "原罪の悪魔龍 グルデムボウ(DMR16極 12/54)",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 6000, "races": ["デーモン・コマンド・ドラゴン"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": ("このクリーチャーをバトルゾーンに出した時、カード名をひとつ選んで言う。"
             "その後、自分の山札の上から５枚をすべてのプレイヤーに見せる。"
             "その中から、選んだ名前を持つカードをすべて手札に加え、残りを自分の墓地に置く。"
             "W・ブレイカー（このクリーチャーはシールドを２枚ブレイクする）"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose_name", "as": "declared_name"},
             {"op": "reveal_until",
              "filter": {"name": {"declared": "declared_name"}},
              "count": 5, "limit": 5, "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "hand", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot717_cards_parse():
    d = find(CONVERTED, CARD)
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_001
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"]
    assert len(parsed.abilities) == 2  # double_breaker 展開＋誘発
    assert parsed.abilities[1]["kind"] == "trigger"


def _defns(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player))


def _run_cip(rules, declare_name, max_steps=400):
    e = setup(rules,
              {"hand": [CARD], "mana": ["T008"] * 6,
               "deck": ["T001", "T001", "T008", "T016", "T019"]},
              {},
              filler="T003", deck_size=20)
    z = e.s.zones["deck"][0]
    tops = []
    for defn in ("T001", "T008", "T001", "T016", "T019"):
        cid = next(c for c in z if e.s.cards[c].defn == defn)
        z.remove(cid)
        tops.append(cid)
    e.s.zones["deck"][0] = tops + z
    declared = {}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1 and declared:
            return e
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_name":
            names = [o["name"] for o in d["options"]]
            assert declare_name in names, names[:10]
            declared["name"] = declare_name
            e.answer([names.index(declare_name)])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("解決後の相手 charge 決定に到達しなかった")


def test_pilot717_cards_matching_names_to_hand(rules):
    """実カードの CIP で「試験用ダミー」を宣言すると、手札に T001 が
    2枚、墓地に残り3枚が置かれる。"""
    e = _run_cip(rules, "試験用ダミー")
    assert _defns(e, "hand", 0) == ["T001", "T001"]
    assert _defns(e, "graveyard", 0) == ["T008", "T016", "T019"]
    assert len(e.s.zones["deck"][0]) == 15


def test_pilot717_cards_no_match_all_to_graveyard(rules):
    """実カードの CIP で上5枚に無い名前を宣言すると、5枚すべてが
    墓地へ。手札は増えない。"""
    e = _run_cip(rules, "知識の泉")
    assert _defns(e, "hand", 0) == []
    assert _defns(e, "graveyard", 0) == ["T001", "T001", "T008", "T016", "T019"]
    assert len(e.s.zones["deck"][0]) == 15
