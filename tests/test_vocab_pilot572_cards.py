"""語彙パイロット第572弾の実カード parse テスト（ラウンド606で登録）。

turn_history_entry 家族:
- dmc55-061 ホップステップ・バッタン: 自分のターン中に自分の
  ドリームメイトかビークル・ビーをバトルゾーンに出していなければ、
  そのターンの終わりに、このクリーチャーを破壊する。
実挙動は実カード自身で固定する（出したターンは自身が
ビークル・ビーなので残り、次のターンに何も出さなければ
破壊される）。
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
    "id": "dmc55-061", "name": "ホップステップ・バッタン",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 7000, "races": ["ビークル・ビー"], "mana": 1,
    "keywords": ["double_breaker"],
    "text": ("自分のターン中に自分のドリームメイトかビークル・ビーを"
             "バトルゾーンに出していなければ、そのターンの終わりに、"
             "このクリーチャーを破壊する。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"all": [
             {"cmp": [{"entered": {"owner": "you",
                                    "filter": {"race_has": "ドリームメイト"}}},
                      "==", 0]},
             {"cmp": [{"entered": {"owner": "you",
                                    "filter": {"race_has": "ビークル・ビー"}}},
                      "==", 0]}]},
         "effect": [
             {"op": "destroy",
              "select": {"ref": "self", "count": 1}}]}],
}


def test_061_registered_form():
    d = find(CONV, "dmc55-061")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dm20-034", "dmc41-009"]
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _run_until_opp_charge(e, plays=()):
    played = []
    first = True
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return played
        first = False
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            hit = next((p for p in plays
                        if p not in played
                        and f"play:{p}" in keys), None)
            if hit is not None:
                e.answer([keys.index(f"play:{hit}")])
                played.append(hit)
                continue
        if d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_061_destroyed_when_nothing_entered():
    """実カード: 場に出たまま何も出さないターンの終わりに破壊。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmc55-061"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    _run_until_opp_charge(e)
    assert "dmc55-061" in _defns(e, "graveyard", 0)
    assert "dmc55-061" not in _defns(e, "bz", 0)


def test_061_self_entry_saves_then_destroyed_next_turn():
    """実カード: 出したターンは残り、次のターンで破壊される。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmc55-061"], "mana": ["T001"] * 4,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played = _run_until_opp_charge(e, plays=("dmc55-061",))
    assert played == ["dmc55-061"]
    assert "dmc55-061" in _defns(e, "bz", 0)
    _run_until_opp_charge(e)
    assert "dmc55-061" in _defns(e, "graveyard", 0)
    assert "dmc55-061" not in _defns(e, "bz", 0)
