"""第612弾 destroy_fallback の実カードテスト。
dmrp15-s03《恒河沙 ベゴマ壊ン》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot612.py）とは
別 invocation で実行すること。踏み台はプロトテストと
同じ（T1263、T001）。
登録形は提出形と一致（source 以外）。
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
    "ムゲンクライム ３（自分のクリーチャーを３体"
    "タップし、 [dd03]支払って、このクリーチャーを"
    "自分の手札または墓地から召喚してもよい）"
    "\nW・ブレイカー\nこのクリーチャーが攻撃する時、"
    "相手のクリーチャーを１体破壊する。それが"
    "できなければ、相手は自身の山札の上から５枚を"
    "墓地に置く。")

FORM = {
    "id": "dmrp15-s03", "name": "恒河沙 ベゴマ壊ン",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 5, "power": 7000,
    "races": ["デーモン・コマンド", "チーム零"],
    "mana": 1,
    "mugen_climb": {"tap": 3, "cost": 3,
                    "civs": ["darkness"]},
    "keywords": ["double_breaker"],
    "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1},
              "as": "d"},
             {"op": "if",
              "cond": {"not": {"exists": {"ref": "d"}}},
              "then": [{"op": "mill", "owner": "opp",
                        "count": 5}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmrp15_s03_form():
    d = find(CONV, "dmrp15-s03")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmrp15-s03") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _attack_player(e, pick_defn=None, max_steps=400):
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return
        if not attacked and d["kind"] == "attack" \
                and d["player"] == 0:
            key = "attack:dmrp15-s03:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif d["kind"] == "choose_cards":
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == pick_defn),
                       0)
            e.answer([idx])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_dmrp15_s03_destroy_when_target_exists(rules):
    """相手のクリーチャーがいれば選んで破壊し、
    ミルは起きない。"""
    e = setup(rules,
              {"bz": ["dmrp15-s03"], "shield": ["T001"] * 5},
              {"bz": ["T001", "T1263"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _attack_player(e, pick_defn="T1263")
    assert _defns(e, "graveyard", 1) == ["T1263"]
    assert _defns(e, "bz", 1) == ["T001"]


def test_dmrp15_s03_mill_when_no_target(rules):
    """相手のクリーチャーがいなければ、かわりに
    相手の山札の上から5枚が墓地に置かれる。"""
    e = setup(rules,
              {"bz": ["dmrp15-s03"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    deck_before = len(e.zlist("deck", 1))
    _attack_player(e)
    assert _defns(e, "graveyard", 1) == ["T001"] * 5
    # 山札の減少は ミル5枚＋相手ターン開始のドロー1枚
    assert len(e.zlist("deck", 1)) == deck_before - 6
