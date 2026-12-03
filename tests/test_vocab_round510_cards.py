"""再変換ラウンド510（cards 側）:
cost_reduce_per_element の登録カード実挙動。

- dm26ex4-007 切札電融 ”銃銃銃“ジョランド:
  自分のエレメント3つで召喚コストが 7→4 に
  なることと、攻撃時に捨てたジョーカーズの
  出た時能力を使うことを登録カードで確認する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot476 import _build, _defns, _drive_attack  # noqa: E402

W = "dm26ex4-007"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_cost_reduce(rules):
    e = _build(rules,
               {"hand": [W], "bz": ["T001", "T001", "T068"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    cid = e.zlist("hand", 0)[0]
    assert e.chars(cid)["pay_cost"] == 4  # 7 - 自分のエレメント3つ


def test_registered_attack_uses_discarded_entry(rules):
    e = _build(rules,
               {"bz": [W], "hand": ["T718"], "deck": ["T001"] * 15},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive_attack(e, "T718",
                  stop=lambda e: "T718" in _defns(e, "graveyard", 0)
                  and len(_defns(e, "hand", 0)) == 2,
                  attacker=W)
    assert "T001" in _defns(e, "graveyard", 1)  # 相手クリーチャー破壊
    assert _defns(e, "hand", 0) == ["T001", "T001"]
