"""再変換ラウンド525（cards 側）:
ultra_dorongo の登録カード実挙動。

- dmr12-026 豚乱舞 ブータン・ジャクソン:
  場にいる間、《乱舞》名エグザイル
  T1344 は召喚できず、別名エグザイル
  T739 と非エグザイル T001 は出せる。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot491 import _build  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_jackson_restriction_blocks_ranbu(rules):
    e = _build(rules,
               {"bz": ["dmr12-026"],
                "hand": ["T1344", "T739", "T001"],
                "mana": ["T008"] * 3 + ["T005"] * 5 + ["T001"] * 3,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1344" not in keys
    assert "play:T739" in keys
    assert "play:T001" in keys
