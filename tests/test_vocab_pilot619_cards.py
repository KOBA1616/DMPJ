"""第619弾 same_race_filter の実カードテスト。
dmex17-cho03《凶星王ダーク・ヒドラ》の登録形
照合と実挙動。プロトテスト
（tests/test_vocab_pilot619.py）とは別 invocation
で実行すること。踏み台はプロトテストと同じ
（T1544＝ダークロードのバニラ、T001＝バニラ
2000、T008＝闇マナ）。登録形は提出形と一致
（source 以外）。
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
    "W・ブレイカー\n"
    "自分のクリーチャーが出た時、そのクリーチャーと同じ"
    "種族を１つでも持つクリーチャーを１体、自分の墓地から"
    "手札に戻してもよい。")

FORM = {
    "id": "dmex17-cho03", "name": "凶星王ダーク・ヒドラ",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 6000, "races": ["ダークロード"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "graveyard", "owner": "you",
                              "count": 1,
                              "filter": {
                                  "types": ["creature"],
                                  "races": {"races_of":
                                            "event.subject"}}},
                   "to": "hand", "reason": "return"}]}]}],
}

SELF = "dmex17-cho03"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmex17_cho03_form():
    d = find(CONV, "dmex17-cho03")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmex17-cho03") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_enter(e, play_key, may_answer, pick=None, max_steps=400):
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index(may_answer)])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards" and pick is not None:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == pick]
            assert idx, f"{pick} が候補に無い"
            e.answer(idx[:1])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_dmex17_cho03_return_shared_race(rules):
    """ダークロードが出ると、墓地のダークロードが
    候補になり（種族テストの T001 はならない）、
    選んだ1体が手札に戻る。"""
    e = setup(rules,
              {"bz": [SELF], "hand": ["T1544"],
               "mana": ["T008", "T001", "T001"],
               "graveyard": ["T1544", SELF, "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T1544", "yes", pick=SELF)
    assert SELF in _defns(e, "hand", 0)
    assert _defns(e, "graveyard", 0) == ["T001", "T1544"]


def test_dmex17_cho03_decline(rules):
    """対照: may を断れば何も戻らない。"""
    e = setup(rules,
              {"bz": [SELF], "hand": ["T1544"],
               "mana": ["T008", "T001", "T001"],
               "graveyard": ["T1544", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, "play:T1544", "no")
    assert _defns(e, "graveyard", 0) == ["T001", "T1544"]


def test_dmex17_cho03_self_entry_triggers(rules):
    """ヒドラ自身を出すと、墓地のダークロードが
    手札に戻る。"""
    e = setup(rules,
              {"hand": [SELF],
               "mana": ["T008"] + ["T001"] * 5,
               "graveyard": ["T1544"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_enter(e, f"play:{SELF}", "yes")
    assert "T1544" in _defns(e, "hand", 0)
    assert _defns(e, "graveyard", 0) == []
    assert _defns(e, "bz", 0) == [SELF]
