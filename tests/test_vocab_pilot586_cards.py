"""語彙パイロット第586弾の実カード parse テスト（ラウンド620で登録）。

same_power_destroy 家族:
- dm29-013 邪眼皇弟アウグストIII世: このクリーチャー
  または自分の他のクリーチャーをバトルゾーンに出した時、
  そのクリーチャーとパワーが同じ相手のクリーチャーを
  １体破壊する。自分が呪文を唱えた時、相手の手札を見て
  その中から自分が唱えた呪文とコストが同じ呪文を１枚
  選んでもよい。相手はそれを捨てる。
  同値条件は power_le/power_ge・cost_le/cost_ge の対。
  cast 側は choose 束縛が効かないため {cost_of:
  event.subject} の直接参照。
実挙動は踏み台の proto（T001 / T003 / T006 / T068 /
T142）で固定する。登録形の text は公式全文（partial の
text は断片のみ）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_EQ_ENT = {"power_of": "ent"}
_EQ_CS = {"cost_of": "event.subject"}

FORM = {
    "id": "dm29-013", "name": "邪眼皇弟アウグストIII世",
    "types": ["creature"], "civs": ["darkness"], "cost": 6,
    "power": 5000, "races": ["ダークロード", "ナイト"],
    "mana": 1,
    "text": ("このクリーチャーまたは自分の他のクリーチャーを"
             "バトルゾーンに出した時、そのクリーチャーと"
             "パワーが同じ相手のクリーチャーを１体破壊する。\n"
             "自分が呪文を唱えた時、相手の手札を見てその中から"
             "自分が唱えた呪文とコストが同じ呪文を１枚選んで"
             "もよい。相手はそれを捨てる。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "choose",
              "select": {"ref": "event.subject"}, "as": "ent"},
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": _EQ_ENT,
                                    "power_ge": _EQ_ENT},
                         "count": 1}}]},
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"]}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "discard",
                  "select": {"zone": "hand", "owner": "opp",
                             "look": True,
                             "filter": {"types": ["spell"],
                                        "cost_le": _EQ_CS,
                                        "cost_ge": _EQ_CS},
                             "count": 1}}]}]}],
}


def test_013_registered_form():
    d = find(CONV, "dm29-013")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_013_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm29-013" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_key, accept=True):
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
            want = "yes" if accept else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_013_destroy_same_power_on_entry():
    """実カード: 出ると同じパワー5000の相手の T068 だけが
    破壊される。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm29-013"],
               "mana": ["dm29-013", "T001", "T001", "T001", "T001",
                        "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068", "T142", "T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:dm29-013")
    assert _defns(e, "bz", 1) == ["T001", "T142"]
    assert _defns(e, "graveyard", 1) == ["T068"]


def test_013_discard_same_cost_spell():
    """実カード: コスト3の T006 を唱えると、相手の手札から
    同じコスト3の T006 だけが捨てられる。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["T006"], "bz": ["dm29-013"],
               "mana": ["T006", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T006", "T003"], "bz": ["T142"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:T006")
    assert _defns(e, "hand", 1) == ["T001", "T003"]
    assert _defns(e, "graveyard", 1) == ["T006"]
