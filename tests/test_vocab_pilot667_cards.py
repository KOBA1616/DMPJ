# -*- coding: utf-8 -*-
"""第667弾の実カードテスト: dmx19-s04《白騎士の精霊アルドラ》（attack_condition）。

実カードでプロト T1597 と同じ挙動（ブロッカーを出したターンだけ
プレイヤーを攻撃できる）になることを確かめる。同名別刷りは
dm32-s02 / dmc64-005 / dmc68-s02（by_product で同名を確認済み）で、
source.aliases として畳み込まれている。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_041 = {
    "id": "dmx19-s04", "name": "白騎士の精霊アルドラ",
    "types": ["creature"], "civs": ["light"],
    "cost": 12, "power": 15500, "races": ["エンジェル・コマンド"], "mana": 1,
    "keywords": ["blocker", "triple_breaker"],
    "text": ("ブロッカーこのターン、自分の「ブロッカー」を持つクリーチャーをバトルゾーンに"
             "出した後でしか、このクリーチャーは相手プレイヤーを攻撃できない。T・ブレイカー"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"cmp": [{"entered": {"owner": "you",
                                     "filter": {"keyword": "blocker"}}},
                        "==", 0]},
         "mod": {"deny": ["attack_player"]}},
    ],
}

GUARDIAN = "dmx19-s04"
BLOCKER = "dm24rp2-053"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, summon_blocker):
    """ターン1に dmx19-s04 が攻撃決定を迎える。
    summon_blocker=False: ブロッカーを出さない。攻撃決定に
    attack:dmx19-s04:player は無く、attack:dmx19-s04:T001 はある。
    summon_blocker=True: main で dm24rp2-053 を召喚してから攻撃決定を迎える。
    attack:dmx19-s04:player があり、選ぶとシールドが3枚割れる。
    照合点は相手ターン2開始の charge 決定。
    """
    e = setup(rules,
              {"hand": [BLOCKER] if summon_blocker else [],
               "mana": ["dm24ex4-062", "dm24ex4-084"],
               "bz": [GUARDIAN], "deck": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = {"attacked": False, "summoned": False, "saw_attack": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1:
            assert st["saw_attack"], "攻撃決定を観測していない"
            if summon_blocker:
                assert st["summoned"], "ブロッカーを召喚していない"
                assert st["attacked"], "プレイヤー攻撃をしていない"
                assert len(_defns(e, "shield", 1)) == 2, \
                    _defns(e, "shield", 1)
                assert BLOCKER in _defns(e, "bz", 0), _defns(e, "bz", 0)
            else:
                assert not st["attacked"], "ブロッカー無しでプレイヤー攻撃した"
                assert len(_defns(e, "shield", 1)) == 5, \
                    _defns(e, "shield", 1)
            assert GUARDIAN in _defns(e, "bz", 0), _defns(e, "bz", 0)
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if summon_blocker and not st["summoned"] \
                    and f"play:{BLOCKER}" in keys:
                e.answer([keys.index(f"play:{BLOCKER}")])
                st["summoned"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            assert not st["saw_attack"], "攻撃決定が2回出た"
            st["saw_attack"] = True
            if summon_blocker:
                assert f"attack:{GUARDIAN}:player" in keys, keys
                e.answer([keys.index(f"attack:{GUARDIAN}:player")])
                st["attacked"] = True
            else:
                assert f"attack:{GUARDIAN}:player" not in keys, keys
                assert f"attack:{GUARDIAN}:T001" in keys, keys
                e.answer([keys.index("pass")])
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


def test_pilot667_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dmx19-s04")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_041
    assert d["source"] == {"official": "dmx19-s04", "review": "pending",
                           "aliases": ["dm32-s02", "dmc64-005", "dmc68-s02"]}, \
        d["source"]
    parse_card(d, TABLES)


def test_pilot667_cards_no_blocker_entered_cannot_attack_player(rules):
    """実カードでもブロッカーを出していないターン、プレイヤー攻撃はできない。"""
    st = _run(rules, summon_blocker=False)
    assert st["saw_attack"] and not st["attacked"] and st["checked"]


def test_pilot667_cards_blocker_entered_can_attack_player(rules):
    """実カードでもブロッカーを出したターン、プレイヤー攻撃できてシールドが3枚割れる。"""
    st = _run(rules, summon_blocker=True)
    assert st["saw_attack"] and st["summoned"] and st["attacked"] and st["checked"]
