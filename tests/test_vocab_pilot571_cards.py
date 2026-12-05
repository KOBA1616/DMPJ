"""語彙パイロット第571弾の実カード parse テスト（ラウンド605で登録）。

smallest_cost_all_destroy 家族:
- dmrp21-005 センメツ邪鬼 ＜ソルフェニ.鬼＞: スター進化。
  出た時、タマシードから進化していれば、相手は自身のコストが
  一番小さい、クリーチャーとタマシードをすべて破壊する。
  攻撃する時または離れた時、自分の手札を1枚捨て、カードを2枚引く。
実挙動は踏み台の proto（T1055 タマシード進化元 / T941 クリーチャー
進化元 / T811・T633・T001・T142 相手の場）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_DISCARD_DRAW = [
    {"op": "move",
     "select": {"zone": "hand", "owner": "you", "count": 1},
     "to": "graveyard", "reason": "discard"},
    {"op": "draw", "count": 2}]

FORM = {
    "id": "dmrp21-005", "name": "センメツ邪鬼 ＜ソルフェニ.鬼＞",
    "types": ["creature", "evolution"], "civs": ["fire"], "cost": 4,
    "power": 6000, "races": ["フェニックス", "鬼レクスターズ"],
    "mana": 1, "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                                {"civs": ["fire"]}]},
    "keywords": ["double_breaker"],
    "text": ("スター進化：レクスターズまたは火のクリーチャー"
             "１体の上に置く。\nW・ブレイカー\n"
             "このクリーチャーが出た時、タマシードから進化して"
             "いれば、相手は自身のコストが一番小さい、クリーチャーと"
             "タマシードをすべて破壊する。\n"
             "このクリーチャーが攻撃する時またはこのカードが"
             "離れた時、自分の手札を１枚捨て、カードを２枚引く。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "if",
              "cond": {"exists": {"under_of": "self",
                                  "filter": {"types": ["tamaseed"]}}},
              "then": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature",
                                                   "tamaseed"]},
                              "extremal": "min_cost",
                              "count": "all"}}]}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [dict(x) for x in _DISCARD_DRAW]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "effect": [dict(x) for x in _DISCARD_DRAW]}],
}


def test_005_registered_form():
    d = find(CONV, "dmrp21-005")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dmrp21-10a"]
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _evolve_and_settle(e, base_defn):
    played = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and not played \
                and "play:dmrp21-005" in keys:
            e.answer([keys.index("play:dmrp21-005")])
            played = True
        elif d["kind"] == "choose_evo_source":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == base_defn), None)
            e.answer([hit] if hit is not None
                     else list(range(d["min"])))
        elif d["kind"] in ("pay_mana", "choose_cards"):
            e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif played and d["kind"] in ("attack", "charge"):
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played


_FOES = ["T001", "T811", "T633", "T142"]


def test_005_tamaseed_base_destroys_smallest():
    """実カード: タマシードから進化すると相手の最小コストの
    クリーチャーとタマシードが破壊される。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmrp21-005"], "bz": ["T1055"],
               "mana": ["T1442"] * 4, "shield": ["T001"] * 5},
              {"bz": list(_FOES), "shield": ["T001"] * 5})
    _evolve_and_settle(e, "T1055")
    assert sorted(_defns(e, "graveyard", 1)) == ["T001", "T811"]
    assert sorted(_defns(e, "bz", 1)) == ["T142", "T633"]


def test_005_creature_base_no_destroy():
    """実カード: クリーチャーから進化では何も破壊されない。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmrp21-005"], "bz": ["T941"],
               "mana": ["T1442"] * 4, "shield": ["T001"] * 5},
              {"bz": list(_FOES), "shield": ["T001"] * 5})
    _evolve_and_settle(e, "T941")
    assert _defns(e, "graveyard", 1) == []
    assert sorted(_defns(e, "bz", 1)) == sorted(_FOES)
