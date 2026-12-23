# -*- coding: utf-8 -*-
"""第662弾の実カードテスト: dm22-029《冥界の手》（shuffle_own_shields）。

実カードでプロト T1592 と同じ挙動（自分のシールドをすべて裏向きにし、
シャッフルして並べる）になることを確かめる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_017 = {
    "id": "dm22-029", "name": "冥界の手",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 1, "mana": 1,
    "text": "自分のシールドをすべて裏向きにし、シャッフルして並べる。",
    "spell": [
        {"op": "flip_down",
         "select": {"zone": "shield", "owner": "you", "count": "all"}},
        {"op": "shuffle", "zone": "shield"},
    ],
}

SPELL = "dm22-029"
SHIELDS = ["T001", "T003", "T012", "T1065", "T532"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _shield_defns(e, p):
    return [e.s.cards[c].defn for c in e.zlist("shield", p)]


def _run(rules):
    e = setup(rules,
              {"hand": [SPELL], "mana": ["T1065"], "shield": list(SHIELDS),
               "bz": ["T001"]},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for c in e.zlist("shield", 0)[:2]:
        e.s.cards[c].face_up = True
    before = _shield_defns(e, 0)
    assert before == list(reversed(SHIELDS)), before
    assert [e.s.cards[c].face_up for c in e.zlist("shield", 0)] == [True, True, False, False, False]
    st = {"cast": False, "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if not st["cast"] and f"play:{SPELL}" in keys:
                e.answer([keys.index(f"play:{SPELL}")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 1:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and st["cast"] and not st["checked"]:
                assert all(not e.s.cards[c].face_up for c in e.zlist("shield", 0)), \
                    "表向きのシールドが残っている"
                after = _shield_defns(e, 0)
                assert sorted(after) == sorted(before), f"シールドの顔ぶれが変わった: {after}"
                assert after != before, f"シャッフルで並びが変わっていない: {after}"
                assert _shield_defns(e, 1) == ["T001"] * 5
                st["checked"] = True
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot662_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dm22-029")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_017
    parse_card(d, TABLES)


def test_pilot662_cards_shields_flip_down_and_shuffle(rules):
    st = _run(rules)
    assert st["cast"] and st["checked"]
