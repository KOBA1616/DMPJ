"""再変換ラウンド531（delayed_return・第497弾）の
登録カード実挙動テスト。

ラウンド531: 新規登録1件（promoy24-113
愛の終淵 ジャシン帝）・stale クリーンアップ
1件（dm25ex2-008 の rejects 行。本体は
canon の dm26ex4-cho012 として登録済み
だった）・alias 畳み込み0件・差し戻し0。
converted 10,521→10,522 / rejects
1,781→1,779。delayed_return は完全解消。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules  # noqa: E402
from tests.test_vocab_pilot497 import _defn, _drive  # noqa: E402
from tests.test_vocab_pilot497_cards import _build, _jashin_drive, _jashin_scenario, JASHIN  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_round531_registered_jashin_decline(rules):
    """登録済みジャシン帝: 墓地4枚戻しを辞退したら、
    《ジャシン》名のクリーチャーは出ず、墓地に残る。"""
    e = _build(rules,
               {"hand": [JASHIN],
                "mana": ["T874", "T872", "T005"] + ["T001"] * 5,
                "graveyard": ["T001"] * 4 + ["T1355"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play=JASHIN, may_yes=False,
           stop=lambda e: e.s.active == 1)
    assert any(_defn(e, c) == "T1355"
               for c in e.zlist("graveyard", 0))
    assert not any(_defn(e, c) == "T1355"
                   for c in e.zlist("bz", 0))
    assert len(e.zlist("graveyard", 0)) == 5


def test_round531_registered_jashin_turn_end_bottom(rules):
    """登録済みジャシン帝: 出した T1355 はターン
    終わりに山札の一番下に置かれる（下から2番目
    以内ではなく、ちょうど一番下）。"""
    e = _jashin_scenario(rules)
    seen = _jashin_drive(e)
    assert seen["played"]
    deck = [_defn(e, c) for c in e.zlist("deck", 1)]
    assert deck[-1] == "T1355"
    assert deck.count("T1355") == 1
