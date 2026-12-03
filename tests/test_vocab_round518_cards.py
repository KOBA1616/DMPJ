"""再変換ラウンド518（cards 側）:
attack_chance の登録カード実挙動。

- dmex17-124 熱血姫様プリン /
  狩人秘伝ハンター・ファイア: 自分のハンター
  （T1246）の攻撃時に手札から宣言して唱え、
  自分のハンターと相手のクリーチャーを
  バトルさせて破壊すること。
- dmex17-110 緊急機装エクス・コプター /
  合身秘伝メカ・マシーン: バトルゾーンに
  ある時はスマッシュ・バーストで呪文面を
  唱え、カードは場に残ること。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot484 import (  # noqa: E402
    _attack_drive, _build, _defns, _ready_attacker)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_prin_attack_chance(rules):
    e = _build(rules,
               {"bz": ["T1246"], "hand": ["dmex17-124"]},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _ready_attacker(e, "T1246")
    seen = _attack_drive(
        e, "T1246", "dmex17-124",
        stop=lambda e: "T001" in _defns(e, "graveyard", 1),
        choose_defn="T1246")
    assert seen["declare"]
    assert "T001" in _defns(e, "graveyard", 1)
    assert "dmex17-124" in _defns(e, "graveyard", 0)
    assert "T1246" in _defns(e, "bz", 0)


def test_registered_copter_smash_burst(rules):
    e = _build(rules,
               {"bz": ["dmex17-110"], "hand": []},
               {"deck": ["T001"] * 15})
    _ready_attacker(e, "dmex17-110")
    base = len(e.zlist("hand", 0))
    _attack_drive(
        e, "dmex17-110", "dmex17-110",
        stop=lambda e: len(e.zlist("hand", 0)) >= base + 2)
    assert "dmex17-110" in _defns(e, "bz", 0)
    assert "dmex17-110" not in _defns(e, "graveyard", 0)
    assert len(e.zlist("hand", 0)) >= base + 2
