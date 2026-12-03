"""再変換ラウンド530（cards 側）:
during_attack_restriction の登録カード実挙動。

- dmex19-m6 メテヲシャワァ・ヲヲロラシアタァ:
  攻撃中、相手は自分の手札の枚数以下の
  コストのクリーチャーを出せない。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot496 import _build, _hand_cid  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_meteo_denies_by_hand_count(rules):
    e = _build(rules,
               {"bz": ["dmex19-m6"], "hand": ["T001", "T001"],
                "deck": ["T001"] * 10},
               {"bz": ["T004"], "hand": ["T001", "T142"],
                "deck": ["T001"] * 15})
    seen = {}
    done = {}
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and not done.get("attacked") \
                and "attack:dmex19-m6:player" in keys:
            e.answer([keys.index("attack:dmex19-m6:player")])
            done["attacked"] = True
            continue
        if done.get("attacked") and not done.get("checked"):
            seen["low"] = e.permits(_hand_cid(e, 1, "T001"),
                                    "enter_bz")
            seen["high"] = e.permits(_hand_cid(e, 1, "T142"),
                                     "enter_bz")
            done["checked"] = True
        if "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if done.get("checked"):
            break
    assert done.get("attacked") and done.get("checked")
    assert seen["low"] is False
    assert seen["high"] is True
