"""第635弾 trigger_when_battling の実カードテスト。
dm24-037《猛菌霊樹レインバレル》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot635.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias dm24-037cc を畳み込み）。
実挙動は T1560 型と同形で、実カードで次を確認する。
- 攻撃側のバトルで多色1枚を捲るとパワー 8000、相手 T001 が墓地へ
- 防御側のバトルでも誘発し、多色1枚でパワー 8000、相手 T001 が墓地へ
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

CARD = "dm24-037"

EFFECT_037 = [
    {"op": "reveal_until", "filter": {}, "count": 2, "as": "seen"},
    {"op": "if",
     "cond": {"cmp": [{"count": {"ref": "seen",
                                 "filter": {"multicolor": True}}}, "==", 2]},
     "then": [{"op": "modify", "select": {"ref": "self"},
               "mod": {"power": 8000}, "duration": "end_of_turn"}]},
    {"op": "if",
     "cond": {"cmp": [{"count": {"ref": "seen",
                                 "filter": {"multicolor": True}}}, "==", 1]},
     "then": [{"op": "modify", "select": {"ref": "self"},
               "mod": {"power": 4000}, "duration": "end_of_turn"}]},
    {"op": "move", "select": {"ref": "seen"}, "to": "deck",
     "position": "top", "order": "choose", "reason": "put"},
]

FORM_037 = {
    "id": CARD, "name": "猛菌霊樹レインバレル",
    "types": ["creature"], "civs": ["water", "nature"],
    "cost": 4, "power": 4000,
    "races": ["サイバー・ウイルス", "ミステリー・トーテム"], "mana": 1,
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーがバトルする時、自分の山札の上から２枚を表向きにする。そのターン、このクリーチャーのパワーは、表向きにしたカードの中の多色カード１枚につき、+4000される。その後、表向きにしたカードを好きな順序で自分の山札の上に戻す。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_start", "subject": "self"},
         "effect": EFFECT_037},
        {"kind": "trigger",
         "when": {"event": "battle_start", "opponent": "self"},
         "effect": EFFECT_037},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot635_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_037
    parse_card(d, TABLES)
    assert d["source"]["aliases"] == ["dm24-037cc"]
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(rules, deck, attacker_side=True):
    """実カード dm24-037 のバトルを1回行う（第635弾プロトテストの _drive と同形）。
    戻り値は (e, power_at, saw_order)。"""
    e = setup(rules,
              {"bz": [CARD], "deck": deck, "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == CARD)
    power_at = None
    saw_order = False
    phase = 0
    attacked = False
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if attacked and "T001" in _defns(e, "graveyard", 1):
            return e, power_at, saw_order
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "order_cards":
            saw_order = True
            power_at = e.chars_ro(cid)["power"]
            e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 0:
            if phase == 0 and not attacker_side:
                e.answer([keys.index(f"attack:{CARD}:player")])
                phase = 1
            elif phase == 0 and attacker_side:
                e.answer([keys.index("pass")])
                phase = 1
            elif phase == 2:
                e.answer([keys.index(f"attack:{CARD}:T001")])
                attacked = True
            else:
                e.answer([keys.index("pass")] if "pass" in keys
                         else list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if attacker_side:
                e.answer([keys.index("attack:T001:player")])
                phase = 2
            else:
                e.answer([keys.index(f"attack:T001:{CARD}")])
                phase = 2
                attacked = True
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("バトルの解決を確認できなかった")


def test_pilot635_cards_attacker_one_multicolor(rules):
    """実カードの攻撃側バトル: 多色1枚でパワー 8000、T001 が墓地へ。"""
    e, power, saw_order = _drive(
        rules, ["T001", "T030", "T001"], attacker_side=True)
    assert saw_order
    assert power == 8000
    assert "T001" in _defns(e, "graveyard", 1)
    assert CARD in _defns(e, "bz", 0)


def test_pilot635_cards_defender_one_multicolor(rules):
    """実カードの防御側バトル: 多色1枚でパワー 8000、T001 が墓地へ。"""
    e, power, saw_order = _drive(
        rules, ["T001", "T030"], attacker_side=False)
    assert saw_order
    assert power == 8000
    assert "T001" in _defns(e, "graveyard", 1)
    assert CARD in _defns(e, "bz", 0)
