"""再変換ラウンド519（cards 側）:
opponent_selects_shield の登録カード実挙動。

- dm30-018 森獣妖精ポニーネイチャー:
  相手が選んだのが呪文（T006）なら場には
  出ず、シールドに残ること。
- dm31-044 貴星虫イザハヤテ: 相手が選んだ
  のがサムライでない T006 なら墓地に置き、
  山札の上から新しいシールドを加える
  （シールド総数は不変）こと。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot485 import (  # noqa: E402
    _build, _defns, _play_and_resolve)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_pony_spell_stays(rules):
    e = _build(rules,
               {"hand": ["dm30-018"], "mana": ["T001"] * 7,
                "shield": ["T005", "T006"]},
               {"deck": ["T001"] * 15})
    picked = _play_and_resolve(
        e, "play:dm30-018", "T006",
        stop=lambda e: e.s.step in ("attack", "end")
        and "dm30-018" in _defns(e, "bz", 0))
    assert picked["done"]
    assert "T006" in _defns(e, "shield", 0)
    assert "T006" not in _defns(e, "bz", 0)


def test_registered_hayate_other_to_graveyard_and_shield(rules):
    e = _build(rules,
               {"bz": ["dm31-044", "T655"],
                "shield": ["T930", "T006"],
                "deck": ["T001"] * 15},
               {"hand": ["T056"], "mana": ["T008"] * 3,
                "deck": ["T001"] * 15})
    shields0 = len(e.zlist("shield", 0))
    picked = _play_and_resolve(
        e, "play:T056", "T006",
        stop=lambda e: "T006" in _defns(e, "graveyard", 0),
        target_defn="T655")
    assert picked["done"]
    assert "T006" in _defns(e, "graveyard", 0)
    assert len(e.zlist("shield", 0)) == shields0
    assert "T930" in _defns(e, "shield", 0)
