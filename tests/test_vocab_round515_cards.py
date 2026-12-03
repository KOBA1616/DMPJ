"""再変換ラウンド515（cards 側）:
doron_go の登録カード実挙動。

- dm24ex3-rp2tr05 灼熱連鎖 テスタ・ロッサ:
  自分の《テスタ・ロッサ》（T1318）が破壊される
  と手札から出て、山札上５枚を墓地に置き、
  その中の非エグザイル《テスタ・ロッサ》に
  スピードアタッカーを与えて出し、自分の
  ターンの終わりに山札の下へ戻ること。
- dm26rp2-td001 神聖牙 UK パンク:
  ドロン・ゴーで出た時（手札からの put）も
  出た時能力が働くこと。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot481 import _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_testa_shakunetsu(rules):
    e = _build(rules,
               {"bz": ["T1318"], "hand": ["dm24ex3-rp2tr05", "T011"],
                "mana": ["T005"] * 2,
                "deck": ["T1318", "T001", "T008", "T329", "T153"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T011", choose_defn="T1318",
           stop=lambda e: "T1318" in _defns(e, "bz", 0)
           and "dm24ex3-rp2tr05" in _defns(e, "bz", 0))
    assert "dm24ex3-rp2tr05" in _defns(e, "bz", 0)
    assert "T1318" in _defns(e, "bz", 0)
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1318")
    kws = e.chars_ro(cid).get("keywords") or []
    assert "speed_attacker" in kws, kws
    _drive(e, stop=lambda e: e.s.active == 1)
    assert "T1318" not in _defns(e, "bz", 0)
    assert _defns(e, "deck", 0)[-1] == "T1318"


def test_registered_uk_doron_go_entry(rules):
    e = _build(rules,
               {"bz": ["dm26rp2-td001"],
                "hand": ["dm26rp2-td001", "T011"],
                "mana": ["T005"] * 2, "graveyard": ["T915"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T011", choose_defn="dm26rp2-td001",
           stop=lambda e: "T915" in _defns(e, "bz", 0))
    assert "T915" in _defns(e, "bz", 0)
    assert _defns(e, "bz", 0).count("dm26rp2-td001") == 1
    assert "dm26rp2-td001" in _defns(e, "graveyard", 0)
