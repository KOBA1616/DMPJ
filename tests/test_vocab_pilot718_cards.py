# -*- coding: utf-8 -*-
"""第718弾・実カード側: dm26ex4-cho006 偽りの羅刹 アガサ・エルキュール(DM26EX4 超6/超50)。

登録形: T1700 と同一の誘発2件（相手クリーチャー出場時のシールドから
のデーモン・コマンド出し＋相手呪文唱え時のシールドからの無償唱え）
＋ keywords [triple_breaker]。text は公式行と完全一致。alias
dmx11-015 は source.aliases に格納。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONVERTED = "data/cards/converted.yaml"
CARD = "dm26ex4-cho006"

FORM_001 = {
    "id": CARD,
    "name": "偽りの羅刹 アガサ・エルキュール(DM26EX4 超6/超50)",
    "types": ["creature"], "civs": ["light"],
    "cost": 9, "power": 13500,
    "races": ["デーモン・コマンド", "アンノウン"],
    "mana": 1, "keywords": ["triple_breaker"],
    "text": ("T・ブレイカー\n相手のクリーチャーが出た時、自分のシールドをすべて見て、"
             "その中から進化ではないデーモン・コマンド・クリーチャーを１体出してもよい。\n"
             "相手が呪文を唱えた時、自分のシールドをすべて見て、その中から呪文を１枚、"
             "コストを支払わずに唱えてもよい。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"zone": "shield", "owner": "you",
                              "look": True,
                              "filter": {"types": ["creature"],
                                         "races": ["デーモン・コマンド"],
                                         "evolution": False},
                              "count": 1},
                   "as": "c"},
                  {"op": "move",
                   "select": {"ref": "c", "zone": "shield"},
                   "to": "bz", "reason": "put"},
              ]},
         ]},
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["spell"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "play_free",
                   "select": {"zone": "shield", "owner": "you",
                              "look": True,
                              "filter": {"types": ["spell"]},
                              "count": 1}},
              ]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot718_cards_parse():
    d = find(CONVERTED, CARD)
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_001
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"]
    assert len(parsed.abilities) == 3  # triple_breaker 展開＋誘発2件
    assert parsed.abilities[1]["kind"] == "trigger"
    assert parsed.abilities[2]["kind"] == "trigger"


def _defns(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player))


def _bz_defns(e, player):
    return sorted(e.s.cards[c].defn for c in e.bz_tops(player))


def _run(rules, mode, max_steps=400):
    if mode == "spell":
        e = setup(rules,
                  {"bz": [CARD], "shield": ["T003", "T003", "T001"]},
                  {"hand": ["T003"], "mana": ["T003", "T003"]},
                  filler="T001", deck_size=20)
    else:
        e = setup(rules,
                  {"bz": [CARD],
                   "shield": ["dm26rp2-054", "dm25-005", "T001"]},
                  {"hand": ["T001"], "mana": ["T001", "T001"]},
                  filler="T001", deck_size=20)
    resolved = {}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if mode == "creature" and kind == "charge" and d.get("player") == 0 \
                and resolved.get("chosen"):
            return e
        if mode == "decline" and kind == "charge" and d.get("player") == 0 \
                and resolved.get("may_answered"):
            return e
        if mode == "spell" and kind == "charge" and d.get("player") == 0 \
                and resolved.get("cast"):
            return e
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 1:
            if mode == "spell" and "play:T003" in keys:
                e.answer([keys.index("play:T003")])
            elif mode != "spell" and "play:T001" in keys:
                e.answer([keys.index("play:T001")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            if mode == "decline":
                resolved["may_answered"] = True
                e.answer([keys.index("no")])
            else:
                e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            if mode == "spell":
                idx = next(i for i, k in enumerate(keys) if "T003" in k)
                e.answer([idx])
                resolved["cast"] = True
            else:
                idx = next(i for i, k in enumerate(keys)
                           if "dm26rp2-054" in k)
                e.answer([idx])
                resolved["chosen"] = True
        elif kind == "attack":
            e.answer([keys.index("pass")])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止点に到達しなかった")


def test_pilot718_cards_creature_from_shield(rules):
    """実カードの第1条項: 相手のクリーチャー出場でシールドの
    デーモン・コマンドが場に出る。"""
    e = _run(rules, "creature")
    assert "dm26rp2-054" in _bz_defns(e, 0)
    assert _defns(e, "shield", 0) == ["T001", "dm25-005"]


def test_pilot718_cards_spell_from_shield_free_cast(rules):
    """実カードの第2条項: 相手の呪文唱えでシールドの呪文を無償で
    唱えて2枚引く。"""
    e = _run(rules, "spell")
    assert _defns(e, "hand", 0) == ["T001", "T001", "T001"]
    assert _defns(e, "shield", 0) == ["T001", "T003"]
    assert "T003" in _defns(e, "graveyard", 0)
