"""再変換ラウンド522（cards 側）:
infinite_spell_cost_for_opponent の
登録カード実挙動。

- dm23ex1-043 戦武の無限皇 ジャッキー
  （クリーチャー面）: 相手は呪文を
  唱えられないが、クリーチャーは
  召喚できる。
- dmex16-007 無限皇 ジャッキー: 影響は
  相手だけ。自分の呪文は通常どおり
  唱えられる。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot488 import _build, _opp_main_keys  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_jacky_blocks_opp_spells(rules):
    keys = _opp_main_keys(rules, "dm23ex1-043")
    assert "play:T006" not in keys
    assert "play:T001" in keys


def test_registered_mugen_does_not_block_own_spells(rules):
    e = _build(rules,
               {"bz": ["dmex16-007"], "hand": ["T006"],
                "mana": ["T005"] + ["T001"] * 4,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            assert "play:T006" in keys
            return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("own main not reached")
