"""再変換ラウンド513（cards 側）:
next_spell_cost_reduction の登録カード実挙動。

- dm29-046 魔光人形ドンキノフ: 召喚すると次に
  唱える呪文が最大3・下限1で軽減されること。
- dmr01-080 スペル・セブ・パーロック: 光の
  カードのマナチャージでスペース・チャージが
  誘発し、次に唱える呪文が最大2・下限1で
  軽減されること。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot479 import _build, _defns, _drive, _tapped_mana  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_donki_reduces_next_spell(rules):
    e = _build(rules,
               {"hand": ["dm29-046", "T523"],
                "mana": ["T008", "T329", "T329", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="dm29-046", pay_pick="T001,T001,T008",
           stop=lambda e: "dm29-046" in _defns(e, "bz", 0))
    _drive(e, play="T523",
           stop=lambda e: "T523" in _defns(e, "graveyard", 0))
    assert "T523" in _defns(e, "graveyard", 0)
    assert _tapped_mana(e, 0) == 4   # 召喚3＋詠唱1（3－3→下限1）


def test_registered_parlock_space_charge(rules):
    e = _build(rules,
               {"bz": ["dmr01-080"], "hand": ["T211", "T557"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, charge="T211",
           stop=lambda e: "T211" in _defns(e, "mana", 0))
    _drive(e, play="T557",
           stop=lambda e: "T557" in _defns(e, "graveyard", 0))
    assert "T557" in _defns(e, "graveyard", 0)
    assert _tapped_mana(e, 0) == 1   # 3－2→下限1
