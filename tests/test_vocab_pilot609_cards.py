"""第609弾 shield_force の実カードテスト。
dmex16-080《密林の総督ハックル・キリンソーヤ》の
登録形照合と実挙動。プロトテスト
（tests/test_vocab_pilot609.py）とは別 invocation で
実行すること。踏み台はプロトテストと同じ
T001 / T068 / T1015 / T1037 を使う。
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
    "マナ進化：自然のクリーチャーを１体自分のマナゾーンから"
    "選び、このクリーチャーをその上に重ねつつ出す。\n"
    "シールド・フォース（このクリーチャーを出す時、自分の"
    "シールドを１つ選んでもよい。そのシールドがシールド"
    "ゾーンにある間、このクリーチャーは次の能力を得る）\n"
    "自分のクリーチャーは、それよりパワーの小さい"
    "クリーチャーにブロックされない。")

FORM = {
    "id": "dmex16-080", "name": "密林の総督ハックル・キリンソーヤ",
    "types": ["creature", "evolution"], "civs": ["nature"],
    "cost": 3, "power": 5000, "races": ["ドリームメイト"],
    "mana": 1,
    "evolve_from": {"civs": ["nature"], "types": ["creature"]},
    "evolve_zone": "mana", "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "subject": "self", "to": "bz"},
         "effect": [{"op": "sforce_link"}]},
        {"kind": "static", "sforce": True,
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"deny": [
             {"action": "be_blocked",
              "other": {"power_le": {"sum": [
                  {"power_of": {"ref": "self"}}, -1]}}}]}}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmex16_080_form():
    d = find(CONV, "dmex16-080")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmex16-080") is None


def _summon(e, link=True):
    played = False
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and "play:dmex16-080" in keys:
            e.answer([keys.index("play:dmex16-080")])
            played = True
            continue
        if played and d["kind"] == "attack" and d["player"] == 0:
            return
        if d["kind"] == "choose_evo_source":
            e.answer([0])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            e.answer([0] if link else [])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("攻撃決定に到達しなかった")


def _linked_shield(e, player=0):
    return [c for c in e.zlist("shield", player)
            if e.s.cards[c].sforce_of is not None]


def _watch_block(e):
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "block" and d["player"] == 1:
            return keys
        if d["kind"] == "attack" and d["player"] == 0:
            return None
        if d["player"] == 1 and d["kind"] in ("charge", "main"):
            return None
        if d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("攻撃が解決しなかった")


def _attack_block_keys(e, attacker):
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            key = f"attack:{attacker}:player"
            if key in keys:
                e.answer([keys.index(key)])
                return _watch_block(e)
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("攻撃決定に到達しなかった")


def _setup(rules, blocker):
    return setup(rules,
                 {"hand": ["dmex16-080"], "mana": ["T001"] * 4,
                  "bz": ["T068", "T068"], "shield": ["T001"] * 5},
                 {"bz": [blocker], "shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_dmex16_080_linked_smaller_blocker_cannot_block(rules):
    e = _setup(rules, "T1015")
    _summon(e, link=True)
    assert len(_linked_shield(e)) == 1
    assert len(e.zlist("shield", 1)) == 5
    keys = _attack_block_keys(e, "T068")
    assert keys is None
    assert len(e.zlist("shield", 1)) == 4


def test_dmex16_080_unlinked_blocker_can_block(rules):
    e = _setup(rules, "T1015")
    _summon(e, link=False)
    assert _linked_shield(e) == []
    keys = _attack_block_keys(e, "T068")
    assert keys is not None and any("T1015" in k for k in keys), keys
