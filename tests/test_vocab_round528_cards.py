"""再変換ラウンド528（cards 側）:
face_down_mana の登録カード実挙動。

- dm26ex2-pr009 策士のシダン ニャハン:
  破壊されて離れた時、マナゾーンの
  オラクル・カードを手札に戻せる。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot494 import _build, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_nyahan_leave_returns_oracle(rules):
    e = _build(rules,
               {"bz": ["dm26ex2-pr009"],
                "mana": ["dm26ex2-pr009", "T001"],
                "deck": ["T001"] * 10},
               {"hand": ["T006"], "mana": ["T005"] * 3,
                "deck": ["T001"] * 15})
    _drive(e, play="T006",
           stop=lambda e: any(
               e.s.cards[c].defn == "dm26ex2-pr009"
               for c in e.zlist("hand", 0)))
    mana_defns = [e.s.cards[c].defn for c in e.zlist("mana", 0)]
    assert mana_defns == ["T001"]
