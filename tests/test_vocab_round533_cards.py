"""再変換ラウンド533（battle_win_power_difference・
第499弾）の登録カード実挙動テスト。

ラウンド533: 新規登録2件（dm35-013
黒神龍ギザバッカル / dm35-019
ぶちかまし・ギザスマッシュ）・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0。converted 10,524→10,526 /
rejects 1,777→1,775。
battle_win_power_difference は完全解消。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules  # noqa: E402
from tests.test_vocab_pilot499 import _build, _drive_attack, _shields, _tap_all  # noqa: E402

GIZA = "dm35-013"
SMASH = "dm35-019"


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_round533_registered_giza_no_break_below_4000(rules):
    """登録済みギザバッカル: パワー7000に勝っても
    差2000ではブレイクしない。"""
    e = _build(rules,
               {"bz": [GIZA], "deck": ["T001"] * 15},
               {"bz": ["T198"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T198")
    before = _shields(e, 1)
    attacked = _drive_attack(e, GIZA, "T198",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert any(e.s.cards[c].defn == "T198"
               for c in e.zlist("graveyard", 1))
    assert _shields(e, 1) == before


def test_round533_registered_smash_no_break_without_bonus_kill(rules):
    """登録済みギザスマッシュ: 唱えた後でも、
    パワー差が4000に届かないバトル（+2000込み
    5000対4000、差1000）ではブレイクしない。"""
    e = _build(rules,
               {"hand": [SMASH], "mana": ["T001"] * 3,
                "bz": ["T004"], "deck": ["T001"] * 15},
               {"bz": ["T010"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T010")
    before = _shields(e, 1)
    played = {}
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and f"play:{SMASH}" in keys \
                and not played:
            e.answer([keys.index(f"play:{SMASH}")])
            played["yes"] = True
        elif kind == "attack":
            break
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert played.get("yes")
    attacked = _drive_attack(e, "T004", "T010",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert any(e.s.cards[c].defn == "T010"
               for c in e.zlist("graveyard", 1))
    assert _shields(e, 1) == before
