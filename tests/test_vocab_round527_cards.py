"""再変換ラウンド527（cards 側）:
first_turn_attack_trigger の登録カード
実挙動。

- dm26rp3-s010 祝え！冥帝王 ダイジュ・
  ディダノス: 出たターンでない攻撃では
  手札全捨ては発火しない（相手の手札は
  墓地に落ちない）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot493 import _build  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_daiju_later_turn_no_discard(rules):
    e = _build(rules,
               {"bz": ["dm26rp3-s010"], "deck": ["T001"] * 10},
               {"hand": ["T001", "T002"], "deck": ["T001"] * 15})
    own_phases = 0
    attacked = False
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and d.get("player") == 0:
            own_phases += 1
            if own_phases >= 2:
                ak = [k for k in keys
                      if k.startswith("attack:dm26rp3-s010:")]
                pref = [k for k in ak if k.endswith(":player")] or ak
                e.answer([keys.index(pref[0])])
                attacked = True
                continue
            e.answer([keys.index("pass")])
        elif kind in ("charge", "main") and attacked:
            break
        elif "yes" in keys:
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
    assert attacked
    assert len(e.zlist("graveyard", 1)) == 0  # 捨てられていない
