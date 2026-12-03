"""再変換ラウンド534（break_pre_event・
第500弾）の登録カード実挙動テスト。

ラウンド534: 新規登録1件（dmex02-010
ジョニー＆ジョラゴン 〜Ｊの意志〜）・
alias 畳み込み1件（promoy17-001。別 gap
master_breaker の独立行があったため
手作業で除去）・stale クリーンアップ
0件・差し戻し1件（dmex06-003
ブラッキング・ザ・ジョニー。公開3枚の
着地に確立形が無く、登録後の rejects 行は
HEAD と行全体で完全一致）。converted
10,526→10,527 / rejects 1,775→1,773。
break_pre_event は残り1件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules  # noqa: E402
from tests.test_vocab_pilot500 import _build, _drive, _opp_creatures, _shields  # noqa: E402

JOHNNY = "dmex02-010"


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_round534_registered_johnny_other_chosen(rules):
    """登録済みジョニー＆ジョラゴン: 他の
    クリーチャーを選ぶと、その1ブレイクの
    前に相手クリーチャーを1体だけ破壊する。"""
    e = _build(rules,
               {"hand": [JOHNNY], "mana": ["T423"] * 10,
                "bz": ["T010"], "deck": ["T001"] * 15},
               {"bz": ["T001", "T004"], "deck": ["T001"] * 15})
    before = _shields(e, 1)
    st = _drive(e, play=JOHNNY, choose_pref=["T010"],
                attack="T010",
                stop=lambda e: e.s.active == 1)
    assert st.get("played") and st.get("attacked")
    assert _opp_creatures(e) == 1
    assert _shields(e, 1) == before - 1


def test_round534_registered_johnny_effect_ends(rules):
    """登録済みジョニー＆ジョラゴン: 効果は
    そのターンだけ。次の自分のターンには
    ブレイク前の破壊は起きない。"""
    e = _build(rules,
               {"hand": [JOHNNY], "mana": ["T423"] * 10,
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T004", "T008", "T010"],
                "deck": ["T001"] * 15})
    st = _drive(e, play=JOHNNY, choose_pref=[JOHNNY],
                attack=JOHNNY,
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked")
    assert _opp_creatures(e) == 1
    st2 = _drive(e, attack=JOHNNY,
                 stop=lambda e: _shields(e, 1) < 2)
    assert st2.get("attacked")
    assert _opp_creatures(e) == 1
