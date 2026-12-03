"""再変換ラウンド520（cards 側）:
category_selection の登録カード実挙動。

- dmx17-031 龍素遊戯: 対象外のクロスギア
  T656 は手札に加わらず、山札の一番下へ。
- dmx22a-043 フォーチュン・スロット:
  クリーチャーが２枚あっても手札に加わる
  のは１体だけ。もう１体は山札の一番下へ。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot486 import _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_ryuso_rest_to_bottom(rules):
    e = _build(rules,
               {"hand": ["dmx17-031"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T656", "T329", "T006"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dmx17-031",
           stop=lambda e: "T329" in _defns(e, "hand", 0)
           and "T006" in _defns(e, "hand", 0)
           and "dmx17-031" in _defns(e, "graveyard", 0))
    assert "T656" not in _defns(e, "hand", 0)
    assert _defns(e, "deck", 0)[-1] == "T656"


def test_registered_fortune_one_per_category(rules):
    e = _build(rules,
               {"hand": ["dmx22a-043"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T005", "T001", "T006", "T656"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dmx22a-043",
           stop=lambda e: "T006" in _defns(e, "hand", 0)
           and "T656" in _defns(e, "hand", 0)
           and "dmx22a-043" in _defns(e, "graveyard", 0))
    hand = _defns(e, "hand", 0)
    assert ("T005" in hand) != ("T001" in hand)
    rest = "T001" if "T005" in hand else "T005"
    assert _defns(e, "deck", 0)[-1] == rest
