"""第647弾 reveal_until（count 3）の実カードテスト。
dm24ex2-chog03《エンペラー・キリコ》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot647.py）とは別 invocation
で実行すること。登録形は提出形と一致（source.aliases に同名
別刷り3件を畳み込み）。

実挙動は T1572 型と同形で、実カードで次を確認する。
- 進化元がオリジン（T552）でも出せ、他のクリーチャーが山札
  の下へ行き、山札の上から3体が出る
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm24ex2-chog03"

TEXT_CARD = ("進化：サイバーまたはオリジンの、クリーチャー１体"
             "の上に置く。\nT・ブレイカー\nこのクリーチャーが"
             "出た時、自分の他のクリーチャーをすべて、好きな順序"
             "で山札の下に置く。その後、自分の山札の上から、進化"
             "ではないクリーチャーが３体出るまでカードを表向きに"
             "する。その３体を出し、山札をシャッフルする。")

FORM_CARD = {
    "id": CARD, "name": "エンペラー・キリコ",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 8, "power": 13000,
    "races": ["サイバーロード", "オリジン"],
    "mana": 1, "text": TEXT_CARD,
    "keywords": ["triple_breaker"],
    "evolve_from": {
        "any_of": [
            {"race_has": "サイバー"},
            {"races": ["オリジン"]},
        ],
    },
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "exclude": {"ref": "self"},
                         "count": "all"},
              "to": "deck", "position": "bottom",
              "order": "choose", "reason": "put"},
             {"op": "reveal_until",
              "filter": {"types": ["creature"], "evolution": False},
              "count": 3, "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "shuffle"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot647_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert d["source"].get("aliases") == [
        "dm32-s03", "dmex17-cho15", "promoy25-019"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    if zone == "bz":
        return any(e.s.cards[c].defn == defn
                   and e.s.cards[c].owner == player
                   for c in e.zlist(zone, player))
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_top_defns(e, player):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def test_pilot647_cards_reveal_three_and_put_out(rules):
    """実カード: 進化元オリジンで出し、他のクリーチャーが山札
    の下へ行き、山札の上から3体が出る。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T1482"] * 8,
               "bz": ["T552", "T001", "T053"],
               "shield": ["T001"] * 5,
               "deck": ["T1482", "T004", "T003", "T1062"]},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    saw_order = False
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d["player"] == 0:
            if f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
                played = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "order_cards":
            saw_order = True
            e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if played and len(_bz_top_defns(e, 0)) >= 4:
            break
    assert played
    assert saw_order
    assert sorted(_bz_top_defns(e, 0)) == \
        ["T004", "T1062", "T1482", CARD]
    assert e.s.cards[
        e.s.cards[_bz_cid(e, 0, CARD)].under[0]].defn == "T552"
    assert _in_zone(e, "deck", 0, "T053")
    assert not _in_zone(e, "bz", 0, "T001")
    assert not _in_zone(e, "bz", 0, "T053")
    assert _in_zone(e, "deck", 0, "T003")
    assert len(e.zlist("deck", 0)) == 23
