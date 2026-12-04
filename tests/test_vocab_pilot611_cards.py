"""第611弾 attack_event_trigger の実カードテスト。
dmrp07-026《The ガッツリ漢》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot611.py）とは
別 invocation で実行すること。踏み台はプロトテストと
同じ（dmex08-130《The タンタン漢》、T1263）。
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
    "シンパシー：《漢》と名前にあるクリーチャー（この"
    "クリーチャーを召喚する時支払うコストは、バトル"
    "ゾーンにある自分の《漢》と名前にあるクリーチャー"
    "１体につき１少なくなる。ただしコストは０以下に"
    "ならない）\nW・ブレイカー（このクリーチャーは"
    "シールドを２つブレイクする）\n自分の他の、《漢》と"
    "名前にあるクリーチャーはすべて、パワーを+4000"
    "され、シールドをさらに１つブレイクする。\n自分の"
    "《漢》と名前にあるクリーチャーが攻撃する時、《漢》"
    "と名前にあるクリーチャーを１体、自分のマナゾーン"
    "からバトルゾーンに出してもよい。")

FORM = {
    "id": "dmrp07-026", "name": "The ガッツリ漢",
    "types": ["creature"], "civs": ["nature"],
    "cost": 7, "power": 9000, "races": ["ジョーカーズ"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": TEXT,
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {
                                        "types": ["creature"],
                                        "name_has": "漢"}}},
                 "cost_min": 0}},
        {"kind": "static",
         "affects": {"owner": "you",
                     "filter": {"types": ["creature"],
                                "name_has": "漢"},
                     "other": True},
         "mod": {"power": 4000, "breaks_add": 1}},
        {"kind": "trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "name_has": "漢"}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "mana", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "name_has": "漢"},
                              "count": 1},
                   "to": "bz", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmrp07_026_form():
    d = find(CONV, "dmrp07-026")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmrp07-026") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_dmrp07_026_sympathy(rules):
    """《漢》2体で 7-2=5 になり、マナ5枚で召喚できる。"""
    e = setup(rules,
              {"hand": ["dmrp07-026"],
               "bz": ["dmex08-130", "dmex08-130"],
               "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(300):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "attack" and d["player"] == 0:
            break
        if not played and d["kind"] == "main" \
                and d["player"] == 0 \
                and "play:dmrp07-026" in keys:
            e.answer([keys.index("play:dmrp07-026")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert "dmrp07-026" in _defns(e, "bz", 0)


def _attack_player(e, attacker, may_answer, max_steps=400):
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return
        if not attacked and d["kind"] == "attack" \
                and d["player"] == 0:
            key = f"attack:{attacker}:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index(may_answer)])
        elif d["kind"] == "choose_cards":
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn
                        == "dmex08-130"), 0)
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


def test_dmrp07_026_attack_trigger_puts_from_mana(rules):
    """自分の《漢》が攻撃する時、マナゾーンの《漢》を
    1体バトルゾーンに出せる。"""
    e = setup(rules,
              {"bz": ["dmrp07-026"],
               "mana": ["dmex08-130", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _attack_player(e, "dmrp07-026", "yes")
    assert "dmex08-130" in _defns(e, "bz", 0)
    assert "dmex08-130" not in _defns(e, "mana", 0)


def test_dmrp07_026_other_kan_gets_extra_break(rules):
    """他の《漢》は breaks_add でシールドを2つ
    ブレイクする（5→3）。"""
    e = setup(rules,
              {"bz": ["dmrp07-026", "dmex08-130"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _attack_player(e, "dmex08-130", "no")
    assert len(e.zlist("shield", 1)) == 3
