"""再変換ラウンド514（cards 側）:
per_civilization_selection の登録カード実挙動。

- dm26ex2-mc007 天罪堕将 アルカクラウン:
  山札上５枚から各文明のクリーチャーを１体ずつ
  出し、残りを山札の下に置くこと。
- dm25ex3-td10 ジョー！ジョー！友ジョー！:
  各文明１体ずつ出し、出したクリーチャーに
  スピードアタッカー等が付き、残りを手札に
  加えること。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot480 import _build, _defns, _drive  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_registered_crown_summons_per_civ(rules):
    e = _build(rules,
               {"hand": ["dm26ex2-mc007"],
                "mana": ["T211", "T008"] + ["T001"] * 7,
                "deck": ["T339", "T127", "T329", "T001", "T523"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dm26ex2-mc007",
           stop=lambda e: "T523" in _defns(e, "deck", 0)
           and len(_defns(e, "bz", 0)) >= 5)
    bz = _defns(e, "bz", 0)
    for dn in ("dm26ex2-mc007", "T339", "T127", "T329", "T001"):
        assert dn in bz, dn
    assert _defns(e, "deck", 0)[-1] == "T523"


def test_registered_yujo_summons_grants_and_rest_to_hand(rules):
    e = _build(rules,
               {"hand": ["dm25ex3-td10"],
                "mana": ["T211", "T030", "T008", "T329"]
                        + ["T001"] * 5,
                "deck": ["T339", "T153", "T127", "T329", "T523"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dm25ex3-td10",
           stop=lambda e: "T523" in _defns(e, "hand", 0)
           and len(_defns(e, "bz", 0)) >= 4)
    bz = _defns(e, "bz", 0)
    for dn in ("T339", "T153", "T127", "T329"):
        assert dn in bz, dn
    assert "T523" in _defns(e, "hand", 0)
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T339")
    kws = e.chars_ro(cid).get("keywords") or []
    for kw in ("speed_attacker", "slayer", "blocker"):
        assert kw in kws, (kw, kws)
