"""再変換ラウンド504（第470弾 cast_from_mana）の
登録カード実挙動: 登録済み dm25ex3-rp4s11 /
dmrp11-s12 をマナゾーンから唱える。

- dm25ex3-rp4s11: マナから唱えて、第1条項で墓地の
  T1294（コスト4デーモン・コマンド）、第2条項で
  マナの T1294 が出て、呪文自身は墓地へ。
- dmrp11-s12: マナから唱えてモード1を2回選び、
  呪文自身は墓地ではなく山札の一番下へ。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests.test_vocab_pilot470 import _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def test_round504_matan_cast(rules):
    e = _build(rules,
               {"mana": ["dm25ex3-rp4s11", "T1294", "T008",
                         "T277", "T001", "T001", "T001"],
                "graveyard": ["T1294"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key="play:dm25ex3-rp4s11:mcast",
                    modes=[0, 1],
                    stop=lambda e: len(_defns(e, "bz")) >= 2
                    and "dm25ex3-rp4s11" in _defns(e, "graveyard"))
    assert played == ["play:dm25ex3-rp4s11:mcast"]
    assert _defns(e, "bz").count("T1294") == 2
    assert "dm25ex3-rp4s11" in _defns(e, "graveyard")


def test_round504_ketsudan_mana_cast_bottom(rules):
    e = _build(rules,
               {"mana": ["dmrp11-s12", "T001", "T001", "T001",
                         "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key="play:dmrp11-s12:mcast",
                    modes=[0, 0],
                    stop=lambda e: "dmrp11-s12" in _defns(e, "deck"))
    assert played == ["play:dmrp11-s12:mcast"]
    assert _defns(e, "deck")[-1] == "dmrp11-s12"
    assert "dmrp11-s12" not in _defns(e, "graveyard")
