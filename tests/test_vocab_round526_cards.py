"""再変換ラウンド526（cards 側）:
break_all_except の登録カード実挙動。

- dmr19-s07 音速 ソニックブーム:
  相手のシールドが2つしかない時は
  すべて残す側に選ばれ、ブレイクは
  起きない。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot492 import _build, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_sonic_two_shields_breaks_nothing(rules):
    e = _build(rules,
               {"hand": ["dmr19-s07"], "mana": ["T005"] * 8,
                "deck": ["T001"] * 10},
               {"shield": ["T001", "T002"],
                "deck": ["T001"] * 15})
    hand1 = len(e.zlist("hand", 1))
    _drive(e, play="dmr19-s07",
           stop=lambda e: "dmr19-s07" in
           [e.s.cards[c].defn for c in e.zlist("bz", 0)])
    assert len(e.zlist("shield", 1)) == 2
    assert len(e.zlist("hand", 1)) == hand1
