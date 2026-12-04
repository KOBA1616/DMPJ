"""第622弾 trigger_when_attacking_creature の実カードテスト。
dm11-052《闘気の棘》の登録形照合と実挙動。プロトテスト
（tests/test_vocab_pilot622.py）とは別 invocation
で実行すること。登録形は提出形と一致（source 以外）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

TEXT_052 = ("このクリーチャーがクリーチャーを攻撃する時、そのターンの"
            "終わりまで、このクリーチャーのパワーは+3000される。")

FORM_052 = {
    "id": "dm11-052", "name": "闘気の棘",
    "types": ["creature"], "civs": ["nature"],
    "cost": 4, "power": 3000, "races": ["ビーストフォーク"],
    "mana": 1, "text": TEXT_052,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self",
                  "target": "creature"},
         "effect": [
             {"op": "modify",
              "select": {"ref": "self"},
              "mod": {"power": 3000},
              "duration": "end_of_turn"}]},
    ],
}

TOUKI = "dm11-052"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot622_cards_parse(rules):
    d = find(CONV, TOUKI)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_052
    parse_card(d, TABLES)
    assert find(REAL_Y, TOUKI) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _attack_setup(rules, p0_bz, p1_bz):
    e = setup(rules,
              {"bz": p0_bz, "shield": ["T001"] * 5},
              {"bz": p1_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for c in e.bz_tops(0):
        e.s.cards[c].entered_turn = -1
    return e


def _drive_attack(e, attack_key, max_steps=500):
    """attack_key で攻撃し、相手の charge 決定まで進める。"""
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked and attack_key in keys:
            e.answer([keys.index(attack_key)])
            attacked = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_pilot622_cards_attack_creature_power_up(rules):
    """実カードでも、クリーチャー攻撃で +3000:
    パワー5000の T980 に勝ち、ターン終了時には
    パワー 3000 に戻る。"""
    e = _attack_setup(rules, [TOUKI], ["T980"])
    e.s.cards[_bz_cid(e, 1, "T980")].tapped = True
    _drive_attack(e, f"attack:{TOUKI}:T980")
    assert "T980" in _defns(e, "graveyard", 1)
    assert TOUKI in _defns(e, "bz", 0)
    assert e.chars_ro(_bz_cid(e, 0, TOUKI))["power"] == 3000


def test_pilot622_cards_attack_player_no_power_up(rules):
    """実カードでも、プレイヤー攻撃では誘発せず、
    シールド選択時点でパワー 3000 のまま。"""
    e = _attack_setup(rules, [TOUKI], ["T001"])
    d = e.advance()
    assert d is not None and d["kind"] == "attack", d
    keys = [o["key"] for o in d["options"]]
    assert f"attack:{TOUKI}:player" in keys
    e.answer([keys.index(f"attack:{TOUKI}:player")])
    d = e.advance()
    assert d is not None and d["kind"] in ("block", "choose_shields"), d
    assert e.chars_ro(_bz_cid(e, 0, TOUKI))["power"] == 3000
