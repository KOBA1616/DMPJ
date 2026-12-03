"""再変換ラウンド509（cards 側）:
once_per_turn_graveyard_summon_permission の
登録カード実挙動。

- dm23bd1-011 覇王 スカール-1: 墓地の
  ディスペクターをターン1回だけ召喚できる。
- dm23bd1-012 妖精 ミンメイ-1: マナゾーンの
  ディスペクター召喚の選択肢（:msum）が提示
  される。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot470 import _drive  # noqa: E402
from tests.test_vocab_pilot475 import _build, _defns, _main_keys  # noqa: E402

W1 = "dm23bd1-011"
W2 = "dm23bd1-012"
MANA10 = ["T030", "T008"] + ["T001"] * 8  # T1033（光/闇/自然・10）の支払い


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_graveyard_summon_once(rules):
    e = _build(rules,
               {"bz": [W1], "graveyard": ["T1033", "T1033"],
                "mana": MANA10, "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert "play:T1033:rush" in keys
    _drive(e, play_key="play:T1033:rush",
           stop=lambda e: "T1033" in _defns(e, "bz"))
    assert "T1033" in _defns(e, "bz")
    keys = _main_keys(e)
    assert "play:T1033:rush" not in keys  # ターン1回を使い切った


def test_registered_mana_summon_option(rules):
    e = _build(rules,
               {"bz": [W2], "mana": ["T1033"] + MANA10,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert "play:T1033:msum" in keys
