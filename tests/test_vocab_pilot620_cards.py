"""第620弾 abilities_cannot_be_used の実カードテスト。
dm11-015《タリスマン・リザード》の登録形照合と
実挙動。プロトテスト
（tests/test_vocab_pilot620.py）とは別 invocation
で実行すること。踏み台はプロトテストと同じ
（T009＝出た時ミル1の誘発、T001＝バニラ）。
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

TEXT = "誰も、自分自身のクリーチャーの能力を使うことはできない。"

FORM = {
    "id": "dm11-015", "name": "タリスマン・リザード",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 3000, "races": ["メルト・ウォリアー"],
    "mana": 1, "text": TEXT,
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"]}},
         "mod": {"deny": ["use_ability"]}}],
}

SELF = "dm11-015"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot620_cards_parse(rules):
    d = find(CONV, SELF)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, SELF) is None


def _drive_enter(e, play_key, max_steps=400):
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_pilot620_cards_suppresses_trigger(rules):
    """実カードのタリスマンがいる間、T009 の誘発は
    使えない（ミルされず、相手のドロー分だけ減る）。"""
    e = setup(rules,
              {"bz": [SELF], "hand": ["T009"],
               "mana": ["T009"],  # 水マナが要る
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T009")
    assert len(e.zlist("deck", 1)) == 19
    assert "T009" in [e.s.cards[c].defn for c in e.zlist("bz", 0)]


def test_pilot620_cards_control(rules):
    """対照: タリスマンがいなければ T009 はミルする。"""
    e = setup(rules,
              {"hand": ["T009"], "mana": ["T009"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T009")
    assert len(e.zlist("deck", 1)) == 18
