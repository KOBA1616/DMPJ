"""再変換ラウンド532（stack_creatures_each_player・
第498弾）の登録カード実挙動テスト。

ラウンド532: 新規登録2件（dm26ex2-018
邪眼左神エンドレス / dm25ex3-rp2s02
六番龍 シックスフォール Par滝）・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0。converted 10,522→10,524 /
rejects 1,779→1,777。
stack_creatures_each_player は完全解消。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules  # noqa: E402
from tests.test_vocab_pilot498 import _build, _drive, _scenario, _under_counts  # noqa: E402

ENDLESS = "dm26ex2-018"
SIXFALL = "dm25ex3-rp2s02"


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_round532_registered_endless_decline(rules):
    """登録済みエンドレス: 両プレイヤー分とも
    辞退したら、何も重ならない。"""
    e = _scenario(rules, ENDLESS)
    _drive(e, play=ENDLESS, may_yes=False,
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == []
    assert _under_counts(e, 1) == []
    assert len(e.bz_tops(0)) == 3
    assert len(e.bz_tops(1)) == 2


def test_round532_registered_sixfall_single_side(rules):
    """登録済みシックスフォール: 相手の
    クリーチャーが1体しかいない場合、その側は
    重ならず、自分の側だけ重なる。"""
    e = _build(rules,
               {"hand": [SIXFALL], "mana": ["T003"] * 4,
                "bz": ["T001", "T004"], "deck": ["T001"] * 15},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _drive(e, play=SIXFALL,
           choose_pref=["T004", "T001", "T008", "T010"],
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == [1]
    assert _under_counts(e, 1) == []
    assert len(e.bz_tops(1)) == 1
