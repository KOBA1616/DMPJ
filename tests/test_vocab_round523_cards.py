"""再変換ラウンド523（cards 側）:
exile_category_restriction の登録カード
実挙動。

- dm22ex2-036 制服槍 ブータン: 場にいる
  間、《制服》名エグザイル T1340 は
  召喚できない（別名エグザイルと
  非エグザイルは出せる）。
- dmr11-s03 翔帆轟音 グローバ・ライズ:
  進化で出た時、山札の上から４枚を
  タップしてマナゾーンに置く。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot489 import _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_butan_restriction_blocks(rules):
    e = _build(rules,
               {"bz": ["dm22ex2-036"],
                "hand": ["T1340", "T739", "T001"],
                "mana": ["T005"] * 3 + ["T001"] * 8},
               {"deck": ["T001"] * 15})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1340" not in keys
    assert "play:T739" in keys
    assert "play:T001" in keys


def test_registered_globa_cip_mana_charge(rules):
    e = _build(rules,
               {"hand": ["dmr11-s03"], "bz": ["T915"],
                "mana": ["T001"] * 7,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    mana0 = len(e.zlist("mana", 0))
    _drive(e, play="dmr11-s03",
           stop=lambda e: len(e.zlist("mana", 0)) >= mana0 + 4)
    assert len(e.zlist("mana", 0)) == mana0 + 4
    assert "dmr11-s03" in _defns(e, "bz", 0)
