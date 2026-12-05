# -*- coding: utf-8 -*-
"""第670弾の実カードテスト: dm25ex2-031《神化計画完遂》
（does_not_untap）。

実カードでプロト T1600 と同じ挙動（メカでないクリーチャーの
アンタップ阻止、CIP の全破壊、シンパシーによるコスト軽減）に
なることを確かめる。同名別刷りなし。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_031 = {
    "id": "dm25ex2-031", "name": "神化計画完遂",
    "types": ["creature"], "civs": ["light", "darkness"],
    "cost": 10, "power": 23000,
    "races": ["メカ・ゴッド", "アンノウン"], "mana": 1,
    "keywords": ["quad_breaker"],
    "text": ("シンパシー：メカ（自分のメカ１つにつき、このクリーチャーの召喚コストを１少なくする。ただしコストは０以下にはならない）\n"
             "Q・ブレイカー\n"
             "このクリーチャーが出た時、メカではないクリーチャーをすべて破壊する。\n"
             "メカではないクリーチャーはアンタップしない。"),
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"],
                                               "race_has": "メカ"}}},
                 "cost_min": 0}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "destroy",
                     "select": {"zone": "bz", "owner": "any",
                                "filter": {"types": ["creature"],
                                           "not_race_has": "メカ"},
                                "count": "all"}}]},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"],
                                "not_race_has": "メカ"}},
         "mod": {"deny": ["untap_at_start"]}},
    ],
}

GUARDIAN = "dm25ex2-031"
MECHA = "T1601"  # 踏み台のメカ・クリーチャー（光。光マナ役も兼ねる）
DARK = "T1602"  # 踏み台の闇クリーチャー（闇マナ役）
DUMMY = "T001"  # 非メカの踏み台（種族 テスト）


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _bz_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    if mode == "untap":
        p0 = {"hand": [], "mana": [DUMMY] * 5,
              "bz": [GUARDIAN, DUMMY, MECHA], "deck": [DUMMY],
              "shield": [DUMMY] * 5}
        p1 = {"bz": [DUMMY], "mana": [], "deck": [DUMMY],
              "shield": [DUMMY] * 5}
    elif mode == "cip":
        p0 = {"hand": [GUARDIAN], "mana": [MECHA] * 5 + [DARK] * 5,
              "bz": [DUMMY, MECHA], "deck": [DUMMY], "shield": [DUMMY] * 5}
        p1 = {"bz": [DUMMY], "mana": [DUMMY] * 5, "deck": [DUMMY],
              "shield": [DUMMY] * 5}
    else:  # sympathy
        p0 = {"hand": [GUARDIAN], "mana": [MECHA] * 5 + [DARK] * 4,
              "bz": [MECHA], "deck": [DUMMY], "shield": [DUMMY] * 5}
        p1 = {"bz": [], "mana": [DUMMY] * 5, "deck": [DUMMY],
              "shield": [DUMMY] * 5}
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    st = {"summoned": False, "own_attacked": set(), "opp_attacked": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if mode == "untap" and d.get("player") == 0 \
                    and e.s.turn == 3:
                assert e.s.cards[_bz_cid(e, 0, DUMMY)].tapped, \
                    "非メカの T001 がアンタップしてしまった"
                assert not e.s.cards[_bz_cid(e, 0, MECHA)].tapped, \
                    "メカの T1601 がアンタップしていない"
                assert not e.s.cards[_bz_cid(e, 0, GUARDIAN)].tapped, \
                    "dm25ex2-031 自身がタップしている"
            elif mode == "untap" and d.get("player") == 1 \
                    and e.s.turn == 4:
                assert e.s.cards[_bz_cid(e, 1, DUMMY)].tapped, \
                    "相手の非メカ T001 がアンタップしてしまった"
                st["checked"] = True
                return st
            elif mode in ("cip", "sympathy") and d.get("player") == 1 \
                    and e.s.turn == 2:
                assert st["summoned"], "dm25ex2-031 を召喚していない"
                if mode == "cip":
                    assert sorted(_bz_defns(e, 0)) == \
                        sorted([GUARDIAN, MECHA]), _bz_defns(e, 0)
                    assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                    assert DUMMY in _defns(e, "graveyard", 0), \
                        _defns(e, "graveyard", 0)
                    assert DUMMY in _defns(e, "graveyard", 1), \
                        _defns(e, "graveyard", 1)
                else:
                    mana = e.zlist("mana", 0)
                    assert len(mana) == 9, _defns(e, "mana", 0)
                    assert sum(1 for c in mana
                               if e.s.cards[c].tapped) == 9
                st["checked"] = True
                return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode != "untap" and not st["summoned"] \
                    and f"play:{GUARDIAN}" in keys:
                e.answer([keys.index(f"play:{GUARDIAN}")])
                st["summoned"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if mode == "untap":
                pending = [x for x in (DUMMY, MECHA)
                           if x not in st["own_attacked"]
                           and f"attack:{x}:player" in keys]
                if pending:
                    e.answer([keys.index(f"attack:{pending[0]}:player")])
                    st["own_attacked"].add(pending[0])
                    continue
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if mode == "untap" and not st["opp_attacked"] \
                    and f"attack:{DUMMY}:player" in keys:
                e.answer([keys.index(f"attack:{DUMMY}:player")])
                st["opp_attacked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d["min"])))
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


def test_pilot670_cards_parse():
    assert parse_card(FORM_031, TABLES) is not None


def test_pilot670_cards_non_mecha_do_not_untap(rules):
    st = _run(rules, "untap")
    assert st["checked"]


def test_pilot670_cards_cip_destroys_non_mecha(rules):
    st = _run(rules, "cip")
    assert st["summoned"] and st["checked"]


def test_pilot670_cards_sympathy_reduces_cost(rules):
    st = _run(rules, "sympathy")
    assert st["summoned"] and st["checked"]
