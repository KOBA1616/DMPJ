"""第604弾の実カード parse テスト: dm26sd1-u001
五輪の求道者 清永（distinct_cost_condition、pure 1件。
aliases: dm24ex3-rp4s11 / dm24ex3-rp4sec12 /
dm24rp4-s11 / dm24rp4-sec12 / dm26sd1-u001star）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（コストがすべて異なれば無料実行＋残りをマナへ／
重なりがあれば何も起きない）。
proto 側の検証は test_vocab_pilot604.py。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
CID = "dm26sd1-u001"

TEXT = ("ブロッカー\n"
        "マッハファイター\n"
        "ジャストダイバー（このクリーチャーが出た時、"
        "次の自分のターンのはじめまで、このクリーチャーは"
        "相手に選ばれず、攻撃されない）\n"
        "W・ブレイカー（このクリーチャーはシールドを"
        "２つブレイクする）\n"
        "このクリーチャーが攻撃する時、自分の山札の"
        "上から３枚を表向きにする。それらがすべて"
        "異なるコストなら、その中からコスト９以下の"
        "エレメントを好きな数、コストを支払わずに"
        "実行してもよい。残りをすべてマナゾーンに置く。")

_ATK_MOD = {"kind": "trigger",
            "when": {"event": "move", "to": "bz",
                     "subject": "self"},
            "effect": [{"op": "modify",
                        "select": {"ref": "self"},
                        "mod": {"allow": [
                            {"action": "attack_creature",
                             "other": {"tapped": False}}]},
                        "duration": "end_of_turn"}]}
_DIVER_MOD = {"kind": "trigger",
              "when": {"event": "move", "to": "bz",
                       "subject": "self"},
              "effect": [{"op": "modify",
                          "select": {"ref": "self"},
                          "mod": {"deny": ["be_chosen",
                                           "be_attacked"]},
                          "duration":
                          "until_next_own_turn_start"}]}

FORM = {
    "id": CID, "name": "五輪の求道者 清永",
    "types": ["creature"],
    "civs": ["light", "water", "nature"], "cost": 6,
    "power": 8500,
    "races": ["ドリームメイト", "サムライ", "ウィザード"],
    "mana": 1, "keywords": ["blocker", "double_breaker"],
    "text": TEXT,
    "abilities": [
        _ATK_MOD, _DIVER_MOD,
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 3, "look": True,
                         "count": "all"},
              "as": "pile", "reveal": True},
             {"op": "if",
              "cond": {"cmp": [{"distinct_cost_count":
                                {"ref": "pile"}}, "==", 3]},
              "then": [
                  {"op": "choose",
                   "select": {"ref": "pile",
                              "filter": {"cost_le": 9},
                              "count": "any"},
                   "as": "picks"},
                  {"op": "play_free",
                   "select": {"ref": "picks",
                              "count": "all"}},
                  {"op": "move",
                   "select": {"ref": "pile", "count": "all",
                              "exclude": {"ref": "picks"}},
                   "to": "mana", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dm26sd1_u001_form():
    d = find(CONV, CID)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)
    assert d["source"]["aliases"] == [
        "dm24ex3-rp4s11", "dm24ex3-rp4sec12",
        "dm24rp4-s11", "dm24rp4-sec12", "dm26sd1-u001star"]


def test_dm26sd1_u001_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name, CID) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _deck_top(e, n=3):
    return [e.s.cards[c].defn for c in e.zlist("deck", 0)[:n]]


def _attack_once(rules, deck, pick=None):
    e = setup(rules,
              {"bz": [CID], "deck": deck,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(300):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_shields":
            break
        if d["kind"] == "attack" and d["player"] == 0 \
                and f"attack:{CID}:player" in keys:
            e.answer([keys.index(f"attack:{CID}:player")])
        elif d["kind"] == "choose_cards":
            if pick:
                idx = [j for j, o in enumerate(d["options"])
                       if e.s.cards[o["cid"]].defn == pick]
                e.answer(idx)
            else:
                e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return e


def test_dm26sd1_u001_play_free_and_rest_to_mana(rules):
    """実カード: コストがすべて異なれば、選んだ1枚を
    無料実行し、残りはマナゾーンに置かれる。"""
    e = _attack_once(rules, ["T004", "T001", "T009"],
                     pick="T009")
    assert "T009" in _defns(e, "bz", 0)
    assert _defns(e, "mana", 0) == ["T001", "T004"]


def test_dm26sd1_u001_not_distinct_no_effect(rules):
    """実カード対照: コストに重なりがあれば何も起きず、
    3枚は山札の上に残る。"""
    e = _attack_once(rules, ["T009", "T004", "T004"])
    assert _deck_top(e) == ["T004", "T004", "T009"]
    assert _defns(e, "mana", 0) == []
