# -*- coding: utf-8 -*-
"""第668弾の実カードテスト: dm24rp3-021《メトロ＝トロノーム》
（conditional_player_attack_permission）。

実カードでプロト T1598 と同じ挙動（コスト6を5マナで召喚し、プレイヤーを
攻撃でき、攻撃したらターンの終わりに山札の下へ）になることを確かめる。
同名別刷りは dm24rp3-sec019（by_product で同名を確認済み）で、
source.aliases として畳み込まれている。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_021 = {
    "id": "dm24rp3-021", "name": "メトロ＝トロノーム",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 2, "power": 1000, "races": ["アビスロイヤル"], "mana": 1,
    "keywords": ["slayer"],
    "text": ("スレイヤー（このクリーチャーがバトルする時、バトルの後、相手クリーチャーを破壊する）\n"
             "自分のコスト６以上のカードを使うコストを１少なくする。ただし、コストは０以下にはならない。\n"
             "自分のコスト６以上のクリーチャーが出た時、このターン、そのクリーチャーは相手プレイヤーを攻撃できる。"
             "このターン中に攻撃したら、ターンの終わりにそのクリーチャーを山札の下に置く。"),
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"cost_ge": 6}},
         "mod": {"cost": -1, "cost_min": 1}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "cost_ge": 6}}},
         "effect": [
             {"op": "choose", "select": {"ref": "event.subject"},
              "as": "entered"},
             {"op": "modify", "select": {"ref": "entered"},
              "mod": {"allow": [{"action": "attack_summoning_sick"}],
                      "deny": ["attack_creature"]},
              "duration": "end_of_turn"},
             {"op": "delayed_trigger", "when": {"event": "turn_end"},
              "effect": [
                  {"op": "if",
                   "cond": {"cmp": [{"turn_count": {"kind": "attack_by",
                                                    "ref": "entered"}},
                                    ">=", 1]},
                   "then": [{"op": "move", "select": {"ref": "entered"},
                             "to": "deck", "reason": "put",
                             "position": "bottom"}]},
              ]},
         ]},
    ],
}

GUARDIAN = "dm24rp3-021"
BIG = "dm01-s06"
SMALL = "dm03-027"
MANA = ["dm01-023", "dm20-044", "dm22-044", "dm24rp3-039", "dm24ex3-059"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    """プロトテストと同じ3局面（attack / no_attack / boundary）。
    照合点は相手ターン2開始の charge 決定。"""
    hand = [BIG] if mode in ("attack", "no_attack") else [SMALL]
    mana = MANA if mode in ("attack", "no_attack") else MANA[:4]
    e = setup(rules,
              {"hand": hand, "mana": mana,
               "bz": [GUARDIAN], "deck": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = {"summoned": False, "attacked": False, "saw_attack": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1:
            if mode == "attack":
                assert st["summoned"], "BIG を召喚していない"
                assert st["attacked"], "BIG でプレイヤー攻撃をしていない"
                assert BIG in _defns(e, "deck", 0), \
                    f"BIG が山札の下に無い: bz={_defns(e, 'bz', 0)}"
                assert BIG not in _defns(e, "bz", 0), _defns(e, "bz", 0)
                assert len(_defns(e, "shield", 1)) == 3, \
                    _defns(e, "shield", 1)
            elif mode == "no_attack":
                assert st["summoned"], "BIG を召喚していない"
                assert not st["attacked"], "攻撃していないはず"
                assert BIG in _defns(e, "bz", 0), _defns(e, "bz", 0)
                assert len(_defns(e, "shield", 1)) == 5, \
                    _defns(e, "shield", 1)
            else:
                assert not st["summoned"], "SMALL が出てしまった"
                assert SMALL in _defns(e, "hand", 0), _defns(e, "hand", 0)
            assert GUARDIAN in _defns(e, "bz", 0), _defns(e, "bz", 0)
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode in ("attack", "no_attack") and not st["summoned"] \
                    and f"play:{BIG}" in keys:
                e.answer([keys.index(f"play:{BIG}")])
                st["summoned"] = True
            elif mode == "boundary":
                assert f"play:{SMALL}" not in keys, keys
                if "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d["min"])))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if mode == "attack" and not st["attacked"]:
                assert f"attack:{BIG}:player" in keys, keys
                assert f"attack:{BIG}:T001" not in keys, keys
                e.answer([keys.index(f"attack:{BIG}:player")])
                st["attacked"] = True
                st["saw_attack"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
            if mode != "attack" and not st["saw_attack"]:
                st["saw_attack"] = True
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


def test_pilot668_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dm24rp3-021")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_021
    assert d["source"] == {"official": "dm24rp3-021", "review": "pending",
                           "aliases": ["dm24rp3-sec019"]}, \
        d["source"]
    parse_card(d, TABLES)


def test_pilot668_cards_attack_then_deck_bottom(rules):
    """実カードでもコスト6を5マナで召喚し、プレイヤーを攻撃すると山札の下へ。"""
    st = _run(rules, "attack")
    assert st["summoned"] and st["attacked"] and st["checked"]


def test_pilot668_cards_no_attack_stays(rules):
    """実カードでも攻撃しなければバトルゾーンに残る。"""
    st = _run(rules, "no_attack")
    assert st["summoned"] and not st["attacked"] and st["checked"]


def test_pilot668_cards_cost5_gets_no_reduction(rules):
    """実カードでもコスト5のカードには軽減が付かない。"""
    st = _run(rules, "boundary")
    assert not st["summoned"] and st["checked"]
