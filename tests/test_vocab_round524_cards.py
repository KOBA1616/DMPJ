"""再変換ラウンド524（cards 側）:
exile_filter の登録カード実挙動。

- dmd13-003 裂竜の鉄槌 ヨルムンガルド:
  エグザイルしかいない陣営では何も
  マナゾーンに置かれない（相手側の
  非エグザイル２体だけが置かれる）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot490 import _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_yoru_only_exile_side(rules):
    e = _build(rules,
               {"hand": ["dmd13-003"],
                "bz": ["T1340"],
                "mana": ["T001"] * 8},
               {"bz": ["T001", "T008", "T1340"],
                "mana": ["T001"] * 2,
                "deck": ["T001"] * 15})
    mana1 = len(e.zlist("mana", 1))
    _drive(e, play="dmd13-003",
           stop=lambda e: len(e.zlist("mana", 1)) >= mana1 + 2)
    assert len(e.zlist("mana", 1)) == mana1 + 2
    # エグザイル T1340 は両陣営とも常に候補外で
    # 場に残る（自分側の非エグザイルは
    # ヨルムンガルド自身しかおらず、そちらは
    # 候補になりうる）
    assert "T1340" in _defns(e, "bz", 0)
    assert "T1340" in _defns(e, "bz", 1)
