# -*- coding: utf-8 -*-
"""第669弾の実カードテスト: dm23bd4-030《ガルベリアス・ドラゴン》
（unblockable_while_condition）。

実カードでプロト T1599 と同じ挙動（CIP のマナ置き、ブロックされないこと、
スレイヤー付与、ターン終わりのアンタップ）になることを確かめる。
同名別刷りは dmx22b-085 / promoy2-024（by_product で同名を確認済み）で、
source.aliases として畳み込まれている。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_030 = {
    "id": "dm23bd4-030", "name": "ガルベリアス・ドラゴン",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 7000, "races": ["アーマード・ドラゴン"], "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "text": ("スピードアタッカー\nW・ブレイカー\n"
             "このクリーチャーが出た時、相手の自然のクリーチャーがあれば、自分の山札の上から１枚目をマナゾーンに置く。\n"
             "相手の水のクリーチャーがあれば、このクリーチャーはブロックされない。\n"
             "相手の闇のクリーチャーがあれば、このクリーチャーに「スレイヤー」を与える。\n"
             "相手の光のクリーチャーがあれば、自分のターンの終わりに、このクリーチャーをアンタップする。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["nature"],
                                      "types": ["creature"]}}},
         "effect": [{"op": "mana_put",
                     "select": {"zone": "deck", "owner": "you",
                                "from_top": 1, "count": 1}}]},
        {"kind": "static", "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["water"],
                                      "types": ["creature"]}}},
         "mod": {"deny": ["be_blocked"]}},
        {"kind": "static", "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["darkness"],
                                      "types": ["creature"]}}},
         "mod": {"grant": ["slayer"]}},
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"exists": {"zone": "bz", "owner": "opp",
                           "filter": {"civs": ["light"],
                                      "types": ["creature"]}}},
         "effect": [{"op": "untap", "select": {"ref": "self"}}]},
    ],
}

GUARDIAN = "dm23bd4-030"
NATURE = "dm01-108"
BLOCKER = "dm01-004"
LIGHT = "dm01-075"
DARK_BIG = "dm01-s05"
FIRE_BIG = "dm03-015"
FIRE_MANA = ["dm01-097", "dm01-098", "dm11-050", "dm16-050", "dm18-124",
             "dm18-125"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    """プロトテストと同じ3局面（summon / slayer / slayer_control）。
    照合点は相手ターン2開始の charge 決定。"""
    if mode == "summon":
        p0 = {"hand": [GUARDIAN], "mana": FIRE_MANA,
              "bz": [], "deck": ["T001"], "shield": ["T001"] * 5}
        p1 = {"bz": [NATURE, BLOCKER, LIGHT], "mana": ["T001"] * 5,
              "shield": ["T001"] * 5}
    else:
        target = DARK_BIG if mode == "slayer" else FIRE_BIG
        p0 = {"hand": [], "mana": ["T001"] * 5,
              "bz": [GUARDIAN], "deck": ["T001"], "shield": ["T001"] * 5}
        p1 = {"bz": [target], "mana": ["T001"] * 5, "shield": ["T001"] * 5}
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    if mode != "summon":
        target = DARK_BIG if mode == "slayer" else FIRE_BIG
        e.s.cards[_bz_cid(e, 1, target)].tapped = True
    st = {"summoned": False, "attacked": False, "saw_block": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1:
            if mode == "summon":
                assert st["summoned"], "召喚していない"
                assert st["attacked"], "プレイヤー攻撃をしていない"
                assert not st["saw_block"], "ブロック決定が出た"
                mana = e.zlist("mana", 0)
                assert len(mana) == 7, _defns(e, "mana", 0)
                assert sum(1 for c in mana if e.s.cards[c].tapped) == 6, \
                    [e.s.cards[c].defn for c in mana if e.s.cards[c].tapped]
                assert len(_defns(e, "deck", 0)) == 20, len(_defns(e, "deck", 0))
                assert len(_defns(e, "shield", 1)) == 3, \
                    _defns(e, "shield", 1)
                assert not e.s.cards[_bz_cid(e, 0, GUARDIAN)].tapped, \
                    "ターンの終わりにアンタップされていない"
            elif mode == "slayer":
                assert st["attacked"], "攻撃していない"
                assert GUARDIAN in _defns(e, "graveyard", 0), \
                    _defns(e, "graveyard", 0)
                assert DARK_BIG in _defns(e, "graveyard", 1), \
                    _defns(e, "graveyard", 1)
            else:
                assert st["attacked"], "攻撃していない"
                assert GUARDIAN in _defns(e, "graveyard", 0), \
                    _defns(e, "graveyard", 0)
                assert FIRE_BIG in _defns(e, "bz", 1), _defns(e, "bz", 1)
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode == "summon" and not st["summoned"] \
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
            if mode == "summon" and not st["attacked"]:
                assert f"attack:{GUARDIAN}:player" in keys, keys
                e.answer([keys.index(f"attack:{GUARDIAN}:player")])
                st["attacked"] = True
            elif mode != "summon" and not st["attacked"]:
                target = DARK_BIG if mode == "slayer" else FIRE_BIG
                assert f"attack:{GUARDIAN}:{target}" in keys, keys
                e.answer([keys.index(f"attack:{GUARDIAN}:{target}")])
                st["attacked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block":
            st["saw_block"] = True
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


def test_pilot669_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dm23bd4-030")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_030
    assert d["source"] == {"official": "dm23bd4-030", "review": "pending",
                           "aliases": ["dmx22b-085", "promoy2-024"]}, \
        d["source"]
    parse_card(d, TABLES)


def test_pilot669_cards_summon_cip_unblockable_untap(rules):
    """実カードでも CIP のマナ置き、ブロックされないこと、ターン終わりのアンタップが働く。"""
    st = _run(rules, "summon")
    assert st["summoned"] and st["attacked"] and not st["saw_block"] \
        and st["checked"]


def test_pilot669_cards_slayer_destroys_battle_winner(rules):
    """実カードでも闇クリーチャーがいればスレイヤーが付き、負けた相手も破壊される。"""
    st = _run(rules, "slayer")
    assert st["attacked"] and st["checked"]


def test_pilot669_cards_no_darkness_no_slayer(rules):
    """実カードでも闇クリーチャーがいなければスレイヤーは付かない。"""
    st = _run(rules, "slayer_control")
    assert st["attacked"] and st["checked"]
