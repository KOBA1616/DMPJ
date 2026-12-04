"""語彙パイロット第587弾の実カード parse テスト（ラウンド621で登録）。

cost_comparison_with_milled_card 家族:
- dm17-032 鳥速火炎弾: バトルゾーンにある相手の
  クリーチャーを１体選ぶ。その後、自分の山札の上から
  １枚目を墓地に置く。選んだクリーチャーのコストが、
  墓地に置いたカードのコストより小さければ、その
  クリーチャーを破壊する。
  対象は choose as target、ミルは move as milled で
  束縛し、比較は op if の cmp [{cost_of: target}, '<',
  {cost_of: milled}]。
実挙動は踏み台の proto（T001 / T068 / T142）で固定
する。山札は filler で一色にしてミルするカードの
コストを固定する。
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
    "id": "dm17-032", "name": "鳥速火炎弾",
    "types": ["spell"], "civs": ["fire"], "cost": 4,
    "mana": 1,
    "text": ("バトルゾーンにある相手のクリーチャーを１体選ぶ。"
             "その後、自分の山札の上から１枚目を墓地に置く。"
             "選んだクリーチャーのコストが、墓地に置いたカードの"
             "コストより小さければ、そのクリーチャーを破壊する。"),
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "target"},
        {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "graveyard", "reason": "put", "as": "milled"},
        {"op": "if",
         "cond": {"cmp": [{"cost_of": "target"}, "<",
                          {"cost_of": "milled"}]},
         "then": [
             {"op": "destroy", "select": {"ref": "target"}}]}],
}


def test_032_registered_form():
    d = find(CONV, "dm17-032")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_032_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm17-032" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_key):
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_032_destroy_when_target_cost_smaller():
    """実カード: ミルした T142（コスト7）より対象 T068
    （コスト3）が小さいので破壊される。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm17-032"],
               "mana": ["dm17-032", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068"], "shield": ["T001"] * 5},
              filler="T142", deck_size=20)
    _drive(e, "play:dm17-032")
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "graveyard", 1) == ["T068"]
    assert _defns(e, "graveyard", 0) == ["T142", "dm17-032"]


def test_032_no_destroy_when_milled_smaller():
    """実カード対照: ミルした T001（コスト2）より対象
    T068（コスト3）が大きければ破壊されない。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm17-032"],
               "mana": ["dm17-032", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:dm17-032")
    assert _defns(e, "bz", 1) == ["T068"]
    assert _defns(e, "graveyard", 1) == []
    assert _defns(e, "graveyard", 0) == ["T001", "dm17-032"]
