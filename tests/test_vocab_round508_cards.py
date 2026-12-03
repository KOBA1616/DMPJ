"""再変換ラウンド508（cards 側）: played_free_trigger
の登録カード実挙動。

- dmbd01-001 闇鎧亜キング・アルカディアス:
  コストを支払わずに出た相手クリーチャーの破壊と、
  相手の単色クリーチャーへの召喚コスト+5 を
  登録カードで確認する。
- dmbd21-012 D２V３ 終断のデッドトロン /
  デッドリー・ビッグバン: 無料出場時の相手の
  自己破壊と、呪文面の墓地置き＋フィールド
  ドローを登録カードで確認する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot470 import _drive  # noqa: E402
from tests.test_vocab_pilot474 import _build, _defns  # noqa: E402

W1 = "dmbd01-001"
W2 = "dmbd21-012"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_unpaid_destroy_and_cost_up(rules):
    e = _build(rules,
               {"bz": [W1], "deck": ["T001"] * 15},
               {"hand": ["T1293", "T001"],
                "mana": ["T001"] * 6,
                "deck": ["T001"] * 15})
    hand = {e.s.cards[c].defn: c for c in e.zlist("hand", 1)}
    assert e.chars(hand["T001"])["pay_cost"] == 7  # 2+5
    played = _drive(e, play_key="play:T1293", modes=[1, 0],
                    stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert played == ["play:T1293"]
    assert "T001" in _defns(e, "graveyard", 1)  # 無料出場は破壊
    assert "T001" not in _defns(e, "bz")


def test_registered_self_destroy_and_spell_face(rules):
    e = _build(rules,
               {"bz": [W2], "deck": ["T001"] * 15},
               {"hand": ["T1293"],
                "mana": ["T001"] * 6,
                "deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T1293", modes=[1, 0],
                    stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert played == ["play:T1293"]
    assert "T001" in _defns(e, "graveyard", 1)  # 相手が自身を破壊
    e = _build(rules,
               {"hand": [W2], "mana": ["T008", "T008"],
                "bz": ["T069"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    hand_before = len(_defns(e, "hand", 0))
    played = _drive(e, play_key="play:dmbd21-012:1",
                    stop=lambda e: W2 in _defns(e, "graveyard", 0))
    assert played == ["play:dmbd21-012:1"]
    assert "T001" in _defns(e, "graveyard", 0)
    assert len(_defns(e, "hand", 0)) == hand_before  # フィールドで1ドロー
