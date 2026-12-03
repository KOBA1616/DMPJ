"""再変換ラウンド521（cards 側）:
name_or_filter の登録カード実挙動。

- dmex08-225 東京ミステリーサーカスからの
  挑戦状: 手札の《謎》名呪文 T1335 を
  コストを支払わずに唱える（ドロー＋墓地）。
- dmex08-229 出前百丁 チャル名人:
  《漢》名が山札・手札に無ければ何も
  出ない（シャッフルだけ行われる）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot487 import _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_chosenjo_plays_spell_free(rules):
    e = _build(rules,
               {"hand": ["dmex08-225", "T1335"],
                "mana": ["T001"] * 5,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    hand0 = len(e.zlist("hand", 0))
    _drive(e, play="dmex08-225", pick_defn="T1335",
           stop=lambda e: "T1335" in _defns(e, "graveyard", 0))
    assert "T1335" in _defns(e, "graveyard", 0)
    assert len(e.zlist("hand", 0)) == hand0 - 1


def test_registered_charu_no_kan_no_put(rules):
    e = _build(rules,
               {"hand": ["dmex08-229"],
                "mana": ["T001"] * 9,
                "deck": ["T001"] * 5},
               {"deck": ["T001"] * 15})
    _drive(e, play="dmex08-229",
           stop=lambda e: e.s.step in ("attack", "end")
           and "dmex08-229" in _defns(e, "bz", 0))
    bz = _defns(e, "bz", 0)
    assert bz == ["dmex08-229"]
    assert len(e.zlist("deck", 0)) >= 5
