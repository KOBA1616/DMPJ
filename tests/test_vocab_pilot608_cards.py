"""第608弾 cast_event_trigger の実カードテスト。
dmr23-006《賢犬の精霊龍 ロイヤルワン》の登録形照合と
実挙動。プロトテスト（tests/test_vocab_pilot608.py）
とは別 invocation で実行すること。
踏み台はプロトテストと同じ T1513 / T003 / T001 /
T1497 を使う。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TEXT = (
    "マナゾーンに置く時、このカードはタップして置く。\n"
    "光または水の呪文を自分の手札から唱えた時、その呪文より"
    "コストが小さいクリーチャーを１体、自分の手札から"
    "バトルゾーンに出してもよい。")

_LT = {"sum": [{"cost_of": "event.subject"}, -1]}

FORM = {
    "id": "dmr23-006", "name": "賢犬の精霊龍 ロイヤルワン",
    "types": ["creature"], "civs": ["light", "water"], "cost": 5,
    "power": 5000, "races": ["エンジェル・ドラゴン", "革命軍"],
    "mana": 1, "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast", "from": "hand",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"],
                                         "civs": ["light", "water"]}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "cost_le": _LT},
                             "count": 1},
                  "to": "bz", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmr23_006_form():
    d = find(CONV, "dmr23-006")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmr23-006") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, caster, play_id, may_answer="yes"):
    charges = 0
    prompts = 0
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges += 1
            if charges == 2:
                return prompts
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif d["kind"] == "main" and d["player"] == caster \
                and not played and play_id is not None \
                and f"play:{play_id}" in keys:
            e.answer([keys.index(f"play:{play_id}")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            e.answer([keys.index(may_answer)] if may_answer in keys
                     else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def test_dmr23_006_light_spell_puts_smaller(rules):
    e = setup(rules,
              {"bz": ["dmr23-006"], "hand": ["T1513", "T001", "T068"],
               "mana": ["dmr23-006", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 0, "T1513")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T001", "dmr23-006"]
    assert "T068" in _defns(e, "hand", 0)


def test_dmr23_006_water_spell_puts_cost1(rules):
    e = setup(rules,
              {"bz": ["dmr23-006"], "hand": ["T003", "T1497", "T001"],
               "mana": ["dmr23-006", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 0, "T003")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T1497", "dmr23-006"]
    assert "T001" in _defns(e, "hand", 0)
