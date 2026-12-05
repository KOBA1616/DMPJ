"""第639弾 battle_lose_replacement の実カードテスト。
dm13-034《剛勇傀儡ガシガシ》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot639.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1564 型と同形で、実カードで次を確認する。
- バトルに負けると、墓地へ行かず自分も相手もマナへ行く
- 出し直した2回目のバトルでも同じく置換される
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

CARD = "dm13-034"

FORM_034 = {
    "id": CARD, "name": "剛勇傀儡ガシガシ",
    "types": ["creature"], "civs": ["darkness", "nature"],
    "cost": 3, "power": 2000,
    "races": ["デスパペット", "ワイルド・ベジーズ"], "mana": 1,
    "tap_entry": True,
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーがバトルに負ける時、このクリーチャーを墓地に置くかわりに、そのバトルをしているクリーチャーを２体とも持ち主のマナゾーンに置く。"),
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "battle": True, "subject": "self"},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "mana", "reason": "put"},
             {"op": "move", "select": {"ref": "event.opponent"},
              "to": "mana", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot639_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_034
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot639_cards_battle_lose_replacement(rules):
    e = setup(rules,
              {"bz": [CARD], "hand": [CARD], "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"bz": ["T1139", "T1023"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    checked_leg1 = False
    attacked_t1023 = False
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4 and not checked_leg1:
            assert sorted(_defns(e, "mana", 0)) == ["T001", "T001", "T001", CARD], _defns(e, "mana", 0)
            assert "T1139" in _defns(e, "mana", 1), _defns(e, "mana", 1)
            assert CARD not in _defns(e, "graveyard", 0)
            assert "T1139" not in _defns(e, "graveyard", 1)
            assert _defns(e, "bz", 1) == ["T1023"], _defns(e, "bz", 1)
            checked_leg1 = True
        if attacked_t1023:
            assert sorted(_defns(e, "mana", 0)).count(CARD) == 2, _defns(e, "mana", 0)
            assert "T1023" in _defns(e, "mana", 1), _defns(e, "mana", 1)
            assert CARD not in _defns(e, "graveyard", 0)
            assert "T1023" not in _defns(e, "graveyard", 1)
            assert _defns(e, "bz", 1) == [], _defns(e, "bz", 1)
            return
        if kind == "main" and d["player"] == 0:
            if e.s.turn == 5 and f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 3 and f"attack:{CARD}:T1139" in keys:
                e.answer([keys.index(f"attack:{CARD}:T1139")])
            elif e.s.turn == 7 and f"attack:{CARD}:T1023" in keys:
                e.answer([keys.index(f"attack:{CARD}:T1023")])
                attacked_t1023 = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if e.s.turn == 2 and "attack:T1139:player" in keys:
                e.answer([keys.index("attack:T1139:player")])
            elif e.s.turn == 2 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif e.s.turn == 4 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif e.s.turn == 6 and "attack:T1023:player" in keys:
                e.answer([keys.index("attack:T1023:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_replacement":
            e.answer([0])
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("2回目のバトルの解決を確認できなかった")
