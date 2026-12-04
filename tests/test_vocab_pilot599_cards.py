"""第599弾の実カード parse テスト: dm33-015
ファイナル・アンサー（opponent_choice_discard、
pure 1件）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（相手が選ばれたカードを捨てる／捨てない）。
proto 側の検証は test_vocab_pilot599.py。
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

TEXT = ("相手の手札を見て、その中から１枚選ぶ。"
        "相手はそのカードを捨ててもよい。もしその"
        "カードを捨てない場合、残りの手札をすべて"
        "捨てさせる。")

FORM = {
    "id": "dm33-015", "name": "ファイナル・アンサー",
    "types": ["spell"], "civs": ["darkness"], "cost": 3,
    "mana": 1, "text": TEXT,
    "spell": [
        {"op": "choose",
         "select": {"zone": "hand", "owner": "opp",
                    "look": True, "count": 1},
         "as": "chosen"},
        {"op": "may", "player": "opp",
         "body": [{"op": "discard",
                   "select": {"ref": "chosen"}}],
         "else": [{"op": "discard",
                   "select": {"zone": "hand", "owner": "opp",
                              "count": "all",
                              "exclude": {"ref": "chosen"}}}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dm33_015_form():
    d = find(CONV, "dm33-015")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_dm33_015_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name,
                    "dm33-015") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _cast(rules, opp_discards):
    """実カード dm33-015 を唱え、相手の手札から T002 を
    選び、相手の may を opp_discards で答える。自分の
    攻撃決定で止めた局面を返す（踏み台 T001 を場に
    置くことで攻撃決定が出る）。"""
    e = setup(rules,
              {"hand": ["dm33-015"], "bz": ["T001"],
               "mana": ["T008", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T001", "T002", "T003"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = chose = answered = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if answered and d["player"] == 0:
            return e
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:dm33-015" in keys:
            e.answer([keys.index("play:dm33-015")])
            played = True
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and not chose:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T002"]
            assert idx, keys
            e.answer(idx[:1])
            chose = True
        elif d["kind"] == "yes_no" and d["player"] == 1:
            e.answer([keys.index("yes" if opp_discards else "no")])
            answered = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の攻撃決定に到達しなかった")


def test_dm33_015_opponent_discards_chosen(rules):
    e = _cast(rules, opp_discards=True)
    assert _defns(e, "graveyard", 1) == ["T002"]
    assert _defns(e, "hand", 1) == ["T001", "T003"]


def test_dm33_015_opponent_keeps_chosen_loses_rest(rules):
    e = _cast(rules, opp_discards=False)
    assert _defns(e, "graveyard", 1) == ["T001", "T003"]
    assert _defns(e, "hand", 1) == ["T002"]
