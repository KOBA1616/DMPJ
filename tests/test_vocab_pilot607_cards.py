"""第607弾 same_race_condition の実カードテスト。
dm25-018《龍神 タウロス》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot607.py）とは
別 invocation で実行すること。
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
    "このクリーチャーと同じ種族を持つ自分の他のクリーチャーが"
    "相手プレイヤーを攻撃してブロックされなかった時、そのターン、"
    "そのクリーチャーはシールドをさらに１枚ブレイクする。\n"
    "G・リンク《封神ゴート》の右横。\n"
    "このクリーチャーは、リンクしている時「パワーアタッカー+4000」を得る。")

FORM = {
    "id": "dm25-018", "name": "闘神タウロス",
    "types": ["creature"], "civs": ["water", "fire"], "cost": 6,
    "power": 5000,
    "races": ["ゴッド", "リキッド・ピープル", "ティラノ・ドレイク"],
    "mana": 1, "keywords": ["right_g_link"], "text": TEXT,
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"cmp": [{"link_count": "self"}, ">=", 2]},
         "mod": {"power_when": {"amount": 4000, "when": "attacking"}}},
        {"kind": "trigger",
         "when": {"event": "attack_unblocked",
                  "subject": {"owner": "you", "other": True,
                              "filter": {"races": {"races_of": "self"}}},
                  "target": "player"},
         "effect": [
             {"op": "modify",
              "select": {"ref": "event.subject"},
              "mod": {"breaks_add": 1},
              "duration": "end_of_turn"}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dm25_018_form():
    d = find(CONV, "dm25-018")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dm25-018") is None


def _attack_and_count_shields(rules, attacker, bz=None):
    e = setup(rules, {"bz": bz or ["dm25-018", attacker]}, {})
    assert len(e.zlist("shield", 1)) == 5
    attacked = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            if attacked:
                break
            key = f"attack:{attacker}:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert attacked
    return len(e.zlist("shield", 1))


def test_dm25_018_same_race_attacker_breaks_two(rules):
    assert _attack_and_count_shields(rules, "T531") == 3


def test_dm25_018_self_attack_no_bonus(rules):
    assert _attack_and_count_shields(rules, "dm25-018",
                                     bz=["dm25-018"]) == 4
