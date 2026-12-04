"""第610弾 eternal_omega の実カードテスト。
dmx15-s01《聖忌祭 レイヴ・ディアボロス》の登録形
照合と実挙動。プロトテスト
（tests/test_vocab_pilot610.py）とは別 invocation
で実行すること。踏み台はプロトテストと同じ。
登録形の keywords は submit の正規化で
[eternal_omega, quad_breaker] の順。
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
    "進化-自分のオラクリオン１体の上に置く。"
    "このクリーチャーが攻撃する時、相手の光のクリーチャー、"
    "水のクリーチャー、闇のクリーチャー、火のクリーチャー、"
    "自然のクリーチャーを１体ずつ破壊する。"
    "Q・ブレイカー（このクリーチャーはシールドを４枚ブレイクする）"
    "エターナル・Ω（このクリーチャーがバトルゾーンを離れる時、"
    "かわりに手札に戻す）")


def _destroy(civ):
    return {"op": "destroy",
            "select": {"zone": "bz", "owner": "opp",
                       "filter": {"types": ["creature"],
                                  "civs": [civ]},
                       "count": 1}}


FORM = {
    "id": "dmx15-s01", "name": "聖忌祭 レイヴ・ディアボロス",
    "types": ["creature", "evolution"], "civs": ["zero"],
    "cost": 10, "power": 23000,
    "races": ["オラクリオン", "ワールド・コマンド"],
    "mana": 1, "evolve_from": {"races": ["オラクリオン"]},
    "keywords": ["eternal_omega", "quad_breaker"],
    "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [_destroy("light"), _destroy("water"),
                    _destroy("darkness"), _destroy("fire"),
                    _destroy("nature")]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmx15_s01_form():
    d = find(CONV, "dmx15-s01")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmx15-s01") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_dmx15_s01_attack_destroys_one_per_civ(rules):
    e = setup(rules,
              {"bz": ["dmx15-s01"], "shield": ["T001"] * 5},
              {"bz": ["T1146", "T1146", "T1062", "T1012",
                      "T1069", "T1053"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            break
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked:
            key = "attack:dmx15-s01:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif d["kind"] == "choose_cards":
            e.answer([0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert attacked
    assert _defns(e, "graveyard", 1) == [
        "T1012", "T1053", "T1062", "T1069", "T1146"]
    assert _defns(e, "bz", 1) == ["T1146"]
    assert len(e.zlist("shield", 1)) == 1


def test_dmx15_s01_eternal_omega_returns_to_hand(rules):
    e = setup(rules,
              {"bz": ["dmx15-s01"], "hand": ["T710"],
               "mana": ["T1069"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            break
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and "play:T710" in keys:
            e.answer([keys.index("play:T710")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            idx = next((i for i, k in enumerate(keys)
                        if "dmx15-s01" in k), 0)
            e.answer([idx])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert "dmx15-s01" in _defns(e, "hand", 0)
    assert "dmx15-s01" not in _defns(e, "graveyard", 0)
    assert "dmx15-s01" not in _defns(e, "bz", 0)
