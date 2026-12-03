"""再変換ラウンド506（第472弾 rinfinity）の登録
カード実挙動: 登録済み dm22rp2x-sp2 /
dm23ex2-003 の輪廻∞。

- dm22rp2x-sp2: 場に置いたまま輪廻暴聖を唱え、
  相手2体タップ＋1ドロー＋チャージ1、場に残る。
- dm23ex2-003: 召喚すると支払いマナ含め全て
  アンタップする。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests.test_vocab_pilot470 import _defns  # noqa: E402
from tests.test_vocab_pilot472 import _drive2  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def test_round506_rinne_cast(rules):
    e = _build(rules,
               {"bz": ["dm22rp2x-sp2"],
                "mana": ["T030", "T001", "T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T008"], "deck": ["T001"] * 15})
    hand0 = len(_defns(e, "hand"))
    mana0 = len(_defns(e, "mana"))
    played = _drive2(
        e, play_key="play:dm22rp2x-sp2:1:rinne",
        stop=lambda e: len(_defns(e, "hand")) == hand0 + 1
        and len(_defns(e, "mana")) == mana0 + 1)
    assert played == ["play:dm22rp2x-sp2:1:rinne"]
    assert "dm22rp2x-sp2" in _defns(e, "bz")
    assert all(e.s.cards[c].tapped for c in e.bz_tops(1))


def test_round506_summon_untap(rules):
    e = _build(rules,
               {"hand": ["dm23ex2-003"],
                "mana": ["T001"] * 9,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive2(
        e, play_key="play:dm23ex2-003:0",
        stop=lambda e: "dm23ex2-003" in _defns(e, "bz")
        and not any(e.s.cards[c].tapped
                    for c in e.zlist("mana", 0)))
    assert played == ["play:dm23ex2-003:0"]
    assert not any(e.s.cards[c].tapped
                   for c in e.zlist("mana", 0))
