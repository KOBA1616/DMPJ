"""再変換ラウンド507（cards 側）: enters_tapped_optional
の登録カード実挙動。

- dm24bd5-029 爆転の妖精: タップして出す選択と、
  破壊→マナ置換を登録カードで確認する。
- dm24ex1-083 開運うれぴーマネッキー: 誘引
  （must_be_attacked）で相手の攻撃先が制限される
  ことを登録カードで確認する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot473 import _attack_keys, _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_tap_entry_and_replace(rules):
    e = _build(rules,
               {"hand": ["dm24bd5-029"], "mana": ["T001", "T001"],
                "deck": ["T001"] * 15},
               {"hand": ["T056"], "mana": ["T008", "T008", "T008"],
                "deck": ["T001"] * 15})
    played = _drive(e, play_key="play:dm24bd5-029", yn=0,
                    stop=lambda e: "dm24bd5-029" in _defns(e, "bz"))
    assert played == ["play:dm24bd5-029"]
    c = next(c for c in e.zlist("bz", 0)
             if e.s.cards[c].defn == "dm24bd5-029")
    assert e.s.cards[c].tapped is True  # タップして出た
    played = _drive(e, play_key="play:T056",
                    stop=lambda e: "dm24bd5-029" in _defns(e, "mana", 0))
    assert played == ["play:T056"]
    assert "dm24bd5-029" in _defns(e, "mana", 0)  # 墓地でなくマナへ
    assert "dm24bd5-029" not in _defns(e, "graveyard", 0)


def test_registered_must_be_attacked(rules):
    e = _build(rules,
               {"bz": ["T001"], "deck": ["T001"] * 15},
               {"bz": ["dm24ex1-083", "T001"], "deck": ["T001"] * 15})
    for c in e.zlist("bz", 1):
        e.s.cards[c].tapped = True
    keys = _attack_keys(e, 0)
    attacks = [k for k in keys if k.startswith("attack:")]
    assert attacks == ["attack:T001:dm24ex1-083"]
