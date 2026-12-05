# -*- coding: utf-8 -*-
"""第673弾の実カードテスト: dmr18-007《禁断》（cannot_remove_seal）。

実カードでプロト T1607 と同じ挙動（コマンド出現時の封印解放が起きない、
クリーチャーの remove_seal が働かない）になることを確かめる。同名別刷りは
promoy14-027（by_product で同名・同文を確認済み）で、source.aliases として
畳み込まれている。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_007 = {
    "id": "dmr18-007", "name": "禁断",
    "types": ["creature"], "civs": ["fire"],
    "cost": 9, "power": 9999, "mana": 1,
    "text": "クリーチャーは攻撃できない。クリーチャーは封印を外せない。",
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"]}},
         "mod": {"deny": ["attack_player", "attack_creature", "seal_release"]}},
    ],
    "source": {"official": "dmr18-007", "review": "pending",
               "aliases": ["promoy14-027"]},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _answer_default(e, d):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] in ("yes_no", "may"):
        e.answer([keys.index("yes") if "yes" in keys else 0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def drive(e, stop_at_play=None, max_steps=400):
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done"
        keys = [o["key"] for o in d["options"]]
        if stop_at_play and d["kind"] == "main" and stop_at_play in keys:
            e.answer([keys.index(stop_at_play)])
            return "played"
        _answer_default(e, d)
    raise AssertionError("drive did not settle")


def settle(e, max_steps=14):
    kinds = []
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done", kinds
        kinds.append(d["kind"])
        if d["kind"] == "main":
            return "main", kinds
        _answer_default(e, d)
    return "capped", kinds


def _find(e, defn, zone="bz", p=0):
    return [c for c in e.zlist(zone, p) if e.s.cards[c].defn == defn]


def test_pilot673_cards_parse():
    assert parse_card(FORM_007, TABLES) is not None


def test_pilot673_cards_command_release_blocked(rules):
    """実カードの禁断が出ている間、コマンドが出ても封印は外れない。"""
    e = setup(rules, {"bz": ["dmr18-007"], "hand": ["T129", "T131"], "mana": ["T127"] * 7}, {})
    assert drive(e, "play:T129") == "played"
    settle(e)
    g = _find(e, "T129")[0]
    assert len(e.s.cards[g].seals) == 2
    assert drive(e, "play:T131") == "played"
    _, kinds = settle(e)
    assert "seal_release" not in kinds
    assert len(e.s.cards[g].seals) == 2
    assert e.permits(_find(e, "T131")[0], "seal_release") is False


def test_pilot673_cards_creature_remove_seal_blocked(rules):
    """実カードの禁断が出ている間、クリーチャーの remove_seal は働かない。"""
    e = setup(rules, {"bz": ["dmr18-007"], "hand": ["T129", "T132"],
                      "mana": ["T127"] * 4 + ["T003"] * 3}, {})
    assert drive(e, "play:T129") == "played"
    settle(e)
    g = _find(e, "T129")[0]
    assert len(e.s.cards[g].seals) == 2
    assert drive(e, "play:T132") == "played"
    _, kinds = settle(e)
    assert "choose_cards" not in kinds
    assert len(e.s.cards[g].seals) == 2
