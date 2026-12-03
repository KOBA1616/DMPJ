"""再変換ラウンド529（cards 側）:
power_set の登録カード実挙動。

- dm26rp3-or001 ∑龍: 各ターン、相手の
  クリーチャーがはじめて攻撃する時、
  そのパワーを0にする→破壊される。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot495 import _build, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_sigma_first_opponent_attack(rules):
    e = _build(rules,
               {"bz": ["dm26rp3-or001"], "deck": ["T001"] * 10},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    _drive(e, attack="T005",
           stop=lambda e: any(
               e.s.cards[c].defn == "T005"
               for c in e.zlist("graveyard", 1)))
    assert any(e.s.cards[c].defn == "T005"
               for c in e.zlist("graveyard", 1))
    assert any(e.s.cards[c].defn == "dm26rp3-or001"
               for c in e.zlist("bz", 0))
