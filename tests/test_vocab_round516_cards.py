"""再変換ラウンド516（cards 側）:
exclude_ref の登録カード実挙動。

- dmex14-s04 世界獣龍 テライグニス・
  アクアエル: アバレチェーンで攻撃クリーチャー
  以外の自分のクリーチャーをアンタップし、
  パワー+7000とパワード・ブレイカーを与える
  こと。
- dmex14-027 遅丸の鎖 アチョーボア:
  アバレチェーンでそれ以外の自分の
  クリーチャーをマナゾーンに置き、相手が
  自身のクリーチャーを選んでマナゾーンに
  置くこと。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot482 import (  # noqa: E402
    _build, _cid, _defns, _drive)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_tera_abare_chain(rules):
    e = _build(rules,
               {"bz": ["dmex14-s04", "T005"]},
               {"deck": ["T001"] * 15})
    e.s.cards[_cid(e, "bz", "dmex14-s04", 0)].tapped = True

    def stop(e):
        c = _cid(e, "bz", "dmex14-s04", 0)
        return not e.s.cards[c].tapped \
            and e.chars_ro(c)["power"] == 14000
    _drive(e, attacker="T005", choose_defn="dmex14-s04", stop=stop)
    c = _cid(e, "bz", "dmex14-s04", 0)
    assert e.s.cards[c].tapped is False
    assert e.chars_ro(c)["power"] == 14000
    assert "powered_breaker" in (e.chars_ro(c).get("keywords") or [])


def test_registered_acho_abare_chain(rules):
    e = _build(rules,
               {"bz": ["dmex14-027", "T005", "T001"]},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _drive(e, attacker="T005", choose_defn="T001",
           stop=lambda e: "T001" in _defns(e, "mana", 0))
    _drive(e, choose_defn="T008",
           stop=lambda e: "T008" in _defns(e, "mana", 1))
    assert "T001" in _defns(e, "mana", 0)
    assert "T008" in _defns(e, "mana", 1)
    assert "dmex14-027" in _defns(e, "bz", 0)
