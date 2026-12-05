"""第613弾 cost_eq_count の実カードテスト。
dmex08-135《お届け！スタートデッキ》の登録形照合と
実挙動。プロトテスト（tests/test_vocab_pilot613.py）
とは別 invocation で実行すること。踏み台は
プロトテストと同じ（dmex08-130、T1263、T009、T1062）。
登録形は提出形と一致（source 以外）。partial の
text は退化値だったため公式全文で補ってある。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TEXT = (
    "自分の山札の上から３枚を見る。その中から、"
    "自分のマナゾーンにあるカードの枚数よりコストが"
    "１大きいカードを１枚選び、相手に見せてから自分の"
    "手札に加えてもよい。残りを好きな順序で山札の"
    "一番下に置く。")

_MANA_COUNT = {"count": {"zone": "mana", "owner": "you"}}
_TARGET = {"sum": [_MANA_COUNT, 1]}

FORM = {
    "id": "dmex08-135", "name": "お届け！スタートデッキ",
    "types": ["spell"], "civs": ["water"],
    "cost": 1, "mana": 1,
    "text": TEXT,
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you",
                    "from_top": 3, "look": True,
                    "count": "all"},
         "as": "pile"},
        {"op": "choose",
         "select": {"ref": "pile",
                    "filter": {"cost_le": _TARGET,
                               "cost_ge": _TARGET},
                    "count": 1, "up_to": True},
         "as": "pick", "reveal": True},
        {"op": "move",
         "select": {"ref": "pick"},
         "to": "hand", "reason": "return"},
        {"op": "move",
         "select": {"ref": "pile", "count": "all",
                    "exclude": {"ref": "pick"}},
         "to": "deck", "position": "bottom",
         "order": "choose", "reason": "return"}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmex08_135_form():
    d = find(CONV, "dmex08-135")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmex08-135") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _deck(e, p=0):
    return [e.s.cards[c].defn for c in e.zlist("deck", p)]


def _cast(e, take, max_steps=400):
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if not played and d["kind"] == "main" \
                and d["player"] == 0 \
                and "play:dmex08-135" in keys:
            e.answer([keys.index("play:dmex08-135")])
            played = True
        elif d["kind"] == "pay_mana":
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == "T1062"),
                       None)
            e.answer([idx] if idx is not None
                     else list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "dmex08-130"]
            if take and idx:
                e.answer(idx[:1])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([])
        elif d["kind"] == "order_cards":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("呪文の解決に到達しなかった")


def test_dmex08_135_take_matching_card(rules):
    """マナ3枚→コスト4が対象。コスト4のタンタン漢を
    手札に加え、残り2枚は山札の下へ。"""
    e = setup(rules,
              {"hand": ["dmex08-135"],
               "mana": ["T1062", "T001", "T001"],
               "deck": ["T1263", "T001", "dmex08-130"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _cast(e, take=True)
    assert "dmex08-130" in _defns(e, "hand", 0)
    deck = _deck(e)
    assert sorted(deck[-2:]) == ["T001", "T1263"]
    assert deck[0] == "T001"


def test_dmex08_135_no_matching_card(rules):
    """対照: 対象コストのカードが上3枚になければ
    何も手札に加わらず、3枚は山札の下へ。"""
    e = setup(rules,
              {"hand": ["dmex08-135"],
               "mana": ["T1062", "T001", "T001"],
               "deck": ["T1263", "T001", "T009"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _cast(e, take=True)
    assert "T1263" not in _defns(e, "hand", 0)
    assert "T009" not in _defns(e, "hand", 0)
    deck = _deck(e)
    assert sorted(deck[-3:]) == ["T001", "T009", "T1263"]
