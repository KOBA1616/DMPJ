"""第606弾の実カード parse テスト: dmr05-039
式神ヒズラシィ（cost_eq_card、pure 1件。同名別刷りなし）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（相手がコスト3の呪文を唱えると、同じコスト3の
非進化クリーチャーを手札から出せる）。
proto 側の検証は test_vocab_pilot606.py。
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
CID = "dmr05-039"

TEXT = ("相手が呪文を唱えた時、その呪文と同じコストを"
        "持つ、進化ではないクリーチャーを１体、自分の"
        "手札からバトルゾーンに出してもよい。")

_EQ = {"cost_of": "event.subject"}

FORM = {
    "id": CID, "name": "式神ヒズラシィ",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 4000, "races": ["ワンダー・トリック", "アンノイズ"],
    "mana": 1, "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["spell"]}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "evolution": False,
                                        "cost_le": _EQ,
                                        "cost_ge": _EQ},
                             "count": 1},
                  "to": "bz", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmr05_039_form():
    d = find(CONV, CID)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)
    assert "aliases" not in d["source"]


def test_dmr05_039_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name, CID) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_dmr05_039_put_same_cost_creature(rules):
    """実カード: 相手がコスト3の呪文 T523 を唱えると、
    同じコスト3の非進化クリーチャー T068 を手札から
    出せる（同コストの進化 T077 は候補にならない）。"""
    e = setup(rules,
              {"bz": [CID], "hand": ["T068", "T077"],
               "mana": ["T001"] * 3, "shield": ["T001"] * 5},
              {"hand": ["T523"], "mana": ["T005", "T001", "T001"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    charges = 0
    prompts = 0
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges += 1
            if charges == 2:
                break
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif d["kind"] == "main" and d["player"] == 1 \
                and not played and "play:T523" in keys:
            e.answer([keys.index("play:T523")])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played and prompts == 1
    assert _defns(e, "bz", 0) == ["T068", CID]
    assert "T077" in _defns(e, "hand", 0)
