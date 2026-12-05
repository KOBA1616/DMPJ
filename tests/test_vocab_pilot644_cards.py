"""第644弾 reveal_until_named の実カードテスト。
dmex08-029《激竜ガイアール・Ｂ》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot644.py）とは別 invocation
で実行すること。登録形は提出形と一致（source.aliases 1件は
promoy10-021。同名・同文明・同コスト／パワーの進化クリーチャー
であることを by_product で確認済み）。

実挙動は T1569 型と同形で、実カードで次を確認する。
- 出た時: 名前にボルシャックとある進化ではないクリーチャーが
  出るまで公開し、そのクリーチャーをバトルゾーンに出し、残りを
  墓地に置く
- 進化ではないクリーチャーだけが hit になる
"""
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

CARD = "dmex08-029"

TEXT_CARD = ("進化：自分の、名前に≪ボルシャック≫とあるクリーチャー"
             "１体の上に置く。\nW・ブレイカー（このクリーチャーは"
             "シールドを２つブレイクする）\nこのクリーチャーがバトル"
             "ゾーンに出た時、名前に≪ボルシャック≫とある進化では"
             "ないクリーチャーが出るまで、自分の山札の上からカードを"
             "表向きにする。そのクリーチャーをバトルゾーンに出し、"
             "表向きにした残りのカードを自分の墓地に置く。")

FORM_CARD = {
    "id": CARD, "name": "激竜ガイアール・Ｂ",
    "types": ["creature", "evolution"], "civs": ["fire"],
    "cost": 7, "power": 6000,
    "races": ["レッド・コマンド・ドラゴン", "ハンター"],
    "mana": 1, "text": TEXT_CARD,
    "keywords": ["double_breaker"],
    "evolve_from": {"name_has": "ボルシャック",
                    "types": ["creature"]},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "reveal_until",
              "filter": {"types": ["creature"], "evolution": False,
                         "name_has": "ボルシャック"},
              "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot644_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert d["source"]["aliases"] == ["promoy10-021"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _bz_top_defns(e, player):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, play=None, stop=None, limit=600):
    state = {"played": False}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and play is not None \
                and not state["played"] and play in keys:
            state["played"] = True
            e.answer([keys.index(play)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _setup_evo(rules, deck):
    return setup(rules,
                 {"hand": [CARD], "mana": ["T143"] * 7,
                  "bz": ["T924"], "shield": ["T001"] * 5,
                  "deck": deck},
                 {"shield": ["T001"] * 5},
                 filler="T001")


def test_pilot644_cards_reveals_named_and_puts_to_bz(rules):
    """実カード: 出た時に T003（rest）→T924（hit）と公開し、
    T924 をバトルゾーンに出し、T003 を墓地に置く。"""
    e = _setup_evo(rules, ["T924", "T003"])
    st = _drive(e, play=f"play:{CARD}",
                stop=lambda e: _in_zone(e, "graveyard", 0, "T003"))
    assert st["played"]
    assert sorted(_bz_top_defns(e, 0)) == sorted([CARD, "T924"])
    assert _in_zone(e, "graveyard", 0, "T003")
    assert "T924" not in _zone_defns(e, "deck", 0)
    assert "T003" not in _zone_defns(e, "deck", 0)
    assert len(e.s.cards[_bz_cid(e, 0, CARD)].under) == 1


def test_pilot644_cards_hit_on_top_no_rest(rules):
    """実カード: 山札の上がすぐボルシャックなら rest は空。"""
    e = _setup_evo(rules, ["T924"])
    st = _drive(e, play=f"play:{CARD}",
                stop=lambda e: len(e.bz_tops(0)) == 2)
    assert st["played"]
    assert sorted(_bz_top_defns(e, 0)) == sorted([CARD, "T924"])
    assert _zone_defns(e, "graveyard", 0) == []
