"""語彙パイロット第593弾の実カード parse テスト（ラウンド627で登録）。

compare_mana_count_with_opponents 家族:
- dm23bd7-007 記憶の霧消: S・トリガー呪文。
  マナゾーンのカードが自分のより多い相手１人に
  つき１枚、自分の山札の上から１枚目をタップして
  マナゾーンに置く。「相手１人につき」は２人戦で
  ０/１に縮退するため、op: if の cmp 両辺に
  count 式（zone: mana）を置く形で表した。
実挙動は踏み台の proto（T339 / T001）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM = {
    "id": "dm23bd7-007", "name": "記憶の霧消",
    "types": ["spell"], "civs": ["light"], "cost": 3,
    "mana": 1, "keywords": ["s_trigger"],
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に"
             "加える時、コストを支払わずにすぐ唱えてもよい）\n"
             "マナゾーンのカードが自分のより多い相手１人につき"
             "１枚、自分の山札の上から１枚目をタップして"
             "マナゾーンに置く。"),
    "spell": [
        {"op": "if",
         "cond": {"cmp": [
             {"count": {"zone": "mana", "owner": "opp"}},
             ">",
             {"count": {"zone": "mana", "owner": "you"}}]},
         "then": [
             {"op": "move",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 1},
              "to": "mana", "reason": "put", "tapped": True}]}],
}


def test_007_registered_form():
    d = find(CONV, "dm23bd7-007")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_007_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm23bd7-007" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _run(opp_mana):
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm23bd7-007"], "mana": ["T339"] * 3,
               "shield": ["T001"] * 5},
              {"mana": ["T001"] * opp_mana,
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return e, played
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:dm23bd7-007" in keys:
            e.answer([keys.index("play:dm23bd7-007")])
            played = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_007_more_opponent_mana_puts_one():
    """実カード: 相手のマナ４枚＞自分の３枚なら、
    山札の上から１枚がタップしてマナゾーンに
    置かれる。"""
    e, played = _run(4)
    assert played
    assert len(e.zlist("mana", 0)) == 4
    assert len(e.zlist("deck", 0)) == 19
    assert _defns(e, "graveyard", 0) == ["dm23bd7-007"]
    new_mana = [c for c in e.zlist("mana", 0)
                if e.s.cards[c].defn == "T001"]
    assert len(new_mana) == 1
    assert e.s.cards[new_mana[0]].tapped is True


def test_007_equal_mana_puts_nothing():
    """実カード・対照: 相手のマナが同じ３枚なら
    置かない。"""
    e, played = _run(3)
    assert played
    assert len(e.zlist("mana", 0)) == 3
    assert len(e.zlist("deck", 0)) == 20
    assert _defns(e, "graveyard", 0) == ["dm23bd7-007"]
