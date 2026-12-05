"""語彙パイロット第590弾の実カード parse テスト（ラウンド624で登録）。

filter_by_chosen_card_cost 家族:
- dm23ex3-t04 創世と終焉のゼニスパーク: カードを1枚
  引く。その後、自分の手札を1枚表向きにする。その
  カードのコスト以下の相手のクリーチャーをすべて
  タップする。見せたカードがゼニス・クリーチャーなら、
  タップしたクリーチャーは次の相手のターンのはじめに
  アンタップしない。choose reveal（第585弾）＋
  cost_le {cost_of: shown}（式値フィルタ）＋ op if の
  else＋tap の no_untap_next（第596弾）。
実挙動は踏み台の proto（T787 / T068 / T112 / T339 /
T001 / T142）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_TAP_SEL = {"zone": "bz", "owner": "opp",
            "filter": {"types": ["creature"],
                       "cost_le": {"cost_of": "shown"}},
            "count": "all"}

FORM = {
    "id": "dm23ex3-t04", "name": "創世と終焉のゼニスパーク",
    "types": ["spell"], "civs": ["light"], "cost": 6,
    "mana": 1, "keywords": ["s_trigger"],
    "text": ("S・トリガー（この呪文をシールドゾーンから"
             "手札に加える時、コストを支払わずにすぐ唱えてもよい）\n"
             "カードを１枚引く。その後、自分の手札を１枚表向きに"
             "する。そのカードのコスト以下の相手のクリーチャーを"
             "すべてタップする。見せたカードがゼニス・クリーチャー"
             "なら、タップしたクリーチャーは次の相手のターンの"
             "はじめにアンタップしない。"),
    "spell": [
        {"op": "draw", "count": 1},
        {"op": "choose",
         "select": {"zone": "hand", "owner": "you", "count": 1},
         "reveal": True, "as": "shown"},
        {"op": "if",
         "cond": {"exists": {"ref": "shown",
                             "filter": {"types": ["creature"],
                                        "race_has": "ゼニス"}}},
         "then": [{"op": "tap", "select": _TAP_SEL,
                   "no_untap_next": True}],
         "else": [{"op": "tap", "select": _TAP_SEL}]}],
}


def test_t04_registered_form():
    d = find(CONV, "dm23ex3-t04")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"].get("aliases") == ["dmbd06-015"]
    parse_card(d, TABLES)


def test_t04_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm23ex3-t04" not in ids, name
        assert "dmbd06-015" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _tapped(e, p):
    return {e.s.cards[c].defn: e.s.cards[c].tapped
            for c in e.zlist("bz", p)
            if e.s.cards[c].controller == p}


def _run(shown_defn, until="resolved"):
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm23ex3-t04", shown_defn],
               "mana": ["T339"] * 6,
               "bz": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T112", "T142"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    revealed = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if until == "opp_charge" and d["kind"] == "charge" \
                and d["player"] == 1:
            return e
        if until == "resolved" and revealed \
                and d["kind"] == "attack" and d["player"] == 0:
            return e
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:dm23ex3-t04" in keys:
            e.answer([keys.index("play:dm23ex3-t04")])
            played = True
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            hand_opts = [i for i, o in enumerate(d["options"])
                         if o.get("cid") is not None
                         and e.s.cards[o["cid"]].zone == "hand"
                         and e.s.cards[o["cid"]].controller == 0]
            if hand_opts and played and not revealed:
                pick = next(i for i in hand_opts
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == shown_defn)
                e.answer([pick])
                revealed = True
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止条件に到達しなかった")


def test_t04_zenith_shown_taps_and_freezes():
    """実カード: ゼニス（T787・コスト3）を公開すると
    T001 だけがタップし、相手ターン開始でもアンタップ
    しない。"""
    e = _run("T787", until="resolved")
    assert _tapped(e, 1) == {"T001": True, "T112": False,
                             "T142": False}
    assert _defns(e, "hand", 0) == ["T001", "T787"]
    assert _defns(e, "graveyard", 0) == ["dm23ex3-t04"]
    e = _run("T787", until="opp_charge")
    assert _tapped(e, 1) == {"T001": True, "T112": False,
                             "T142": False}


def test_t04_non_zenith_shown_taps_only():
    """実カード: 非ゼニス（T068・コスト3）では T001 は
    タップするが相手ターン開始でアンタップする。"""
    e = _run("T068", until="resolved")
    assert _tapped(e, 1) == {"T001": True, "T112": False,
                             "T142": False}
    e = _run("T068", until="opp_charge")
    assert _tapped(e, 1) == {"T001": False, "T112": False,
                             "T142": False}
