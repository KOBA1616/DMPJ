"""第638弾 attack_target_condition の実カードテスト。
dm24-104《脈動の化身》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot638.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1563 型と同形で、実カードで次を確認する。
- 闇の T1023 への攻撃では誘発して勝ち、ターン終了時にアンタップされる
- 自然の T1139 への攻撃では誘発せず負けて破壊される
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm24-104"

FORM_104 = {
    "id": CARD, "name": "脈動の化身",
    "types": ["creature"], "civs": ["nature"],
    "cost": 5, "power": 4000,
    "races": ["ミステリー・トーテム"], "mana": 1,
    "text": "このクリーチャーが水または闇のクリーチャーを攻撃する時、このターン、このクリーチャーのパワーは+3000され、ターンの終わりにアンタップされる。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self",
                  "target": {"owner": "opp",
                             "filter": {"civs": ["water", "darkness"]}}},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"power": 3000}, "duration": "end_of_turn"},
             {"op": "delayed_trigger", "when": {"event": "turn_end"},
              "effect": [{"op": "untap", "select": {"ref": "self"}}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot638_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_104
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _cid(e, defn, p):
    for c in e.zlist("bz", p):
        if e.s.cards[c].defn == defn:
            return c
    return None


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot638_cards_attack_target_condition(rules):
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5},
              {"bz": ["T1023", "T1139"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    checked_untap = False
    attacked_t1139 = False
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4 and not checked_untap:
            cid = _cid(e, CARD, 0)
            assert cid is not None
            assert not e.s.cards[cid].tapped, "ターン終了時のアンタップが働いていない"
            assert "T1023" in _defns(e, "graveyard", 1), "T1023 が破壊されていない"
            assert _cid(e, CARD, 0) is not None, "dm24-104 が生き残っていない"
            checked_untap = True
        if attacked_t1139:
            assert CARD in _defns(e, "graveyard", 0), "dm24-104 が破壊されていない"
            assert "T1139" in _defns(e, "bz", 1), "T1139 が生き残っていない"
            return
        if kind == "attack" and d["player"] == 0:
            if e.s.turn == 3 and f"attack:{CARD}:T1023" in keys:
                e.answer([keys.index(f"attack:{CARD}:T1023")])
            elif e.s.turn == 5 and f"attack:{CARD}:T1139" in keys:
                e.answer([keys.index(f"attack:{CARD}:T1139")])
                attacked_t1139 = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if e.s.turn == 2 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif e.s.turn == 2 and "attack:T1139:player" in keys:
                e.answer([keys.index("attack:T1139:player")])
            elif e.s.turn == 4 and "attack:T1139:player" in keys:
                e.answer([keys.index("attack:T1139:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("T1139 への攻撃の解決を確認できなかった")
