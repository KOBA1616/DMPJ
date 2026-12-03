"""再変換ラウンド505（第471弾 from_hand_trigger）の
登録カード実挙動: 登録済み dmrp03-010
ルツパーフェ・パンツァー。

- 手札から召喚すると、出た時誘発で自身が
  マナゾーンに置かれる。
- マナゾーンから出ると（T1293 のモード2）、
  相手のクリーチャー1体が持ち主のマナゾーンに
  置かれ、自身はバトルゾーンに残る。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests.test_vocab_pilot470 import _defns, _drive  # noqa: E402

TARGET = "dmrp03-010"


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def test_round505_from_hand_to_mana(rules):
    e = _build(rules,
               {"hand": [TARGET],
                "mana": ["T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key=f"play:{TARGET}",
                    stop=lambda e: TARGET in _defns(e, "mana"))
    assert played == [f"play:{TARGET}"]
    assert TARGET in _defns(e, "mana")
    assert TARGET not in _defns(e, "bz")


def test_round505_from_mana_trigger(rules):
    e = _build(rules,
               {"hand": ["T1293"],
                "mana": [TARGET, "T001", "T001", "T001",
                         "T001", "T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    played = _drive(
        e, play_key="play:T1293", modes=[1, 0],
        stop=lambda e: TARGET in _defns(e, "bz")
        and "T001" in _defns(e, "mana", 1))
    assert played == ["play:T1293"]
    assert TARGET in _defns(e, "bz")
    assert "T001" not in _defns(e, "bz")
    assert "T001" in _defns(e, "mana", 1)
