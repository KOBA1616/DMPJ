"""語彙パイロット第589弾の実カード parse テスト（ラウンド623で登録）。

cost_less_than_destroyed 家族:
- dm24ex1-031 凰翔竜機マーチ・ルピア: 革命チェンジ
  （partial 構築済みの declare＋swap）／自分の
  ファイアー・バード・クリーチャーが破壊された時、
  それよりコストが小さいファイアー・バード・
  クリーチャーを１体、自分の墓地から出してもよい。
  コスト比較は cost_le に {sum: [{cost_of:
  event.subject}, -1]} の式（dm24ex3-rp1010 の
  確立形）。
実挙動は踏み台の proto（T624 / T650 / T1507）で
固定する。登録形の text は提出形の単一改行のまま。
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
    "id": "dm24ex1-031", "name": "凰翔竜機マーチ・ルピア",
    "types": ["creature"], "civs": ["darkness", "fire"], "cost": 6,
    "power": 6000, "races": ["アーマード・ドラゴン", "ファイアー・バード"],
    "mana": 1,
    "keywords": ["speed_attacker", "slayer", "double_breaker"],
    "text": ("革命チェンジ：コスト３以上のファイアー・バード\n"
             "スピードアタッカー\n"
             "スレイヤー　W・ブレイカー\n"
             "自分のファイアー・バード・クリーチャーが破壊された時、"
             "それよりコストが小さいファイアー・バード・"
             "クリーチャーを１体、自分の墓地から出してもよい。"),
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"cost_ge": 3,
                                         "race_has": "ファイアー・バード"}}},
         "effect": [
             {"op": "swap",
              "out": {"ref": "event.subject"},
              "in": {"ref": "self"}}]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "race_has": "ファイアー・バード"}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "graveyard", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "race_has": "ファイアー・バード",
                                        "cost_le": {"sum": [
                                            {"cost_of": "event.subject"},
                                            -1]}},
                             "count": 1},
                  "to": "bz", "reason": "put"}]}]}],
}


def test_031_registered_form():
    d = find(CONV, "dm24ex1-031")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_031_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm24ex1-031" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_opp_cast(e, pick=None, accept=True):
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0 and played:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 1 and not played \
                and "play:T1507" in keys:
            e.answer([keys.index("play:T1507")])
            played = True
        elif pick is not None and any(pick in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if pick in k)])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            want = "yes" if accept else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_031_put_smaller_when_ally_destroyed():
    """実カード: 自分の T650（コスト3）が破壊されると、
    小さい T624（コスト2）を墓地から出す。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm24ex1-031", "T650"], "graveyard": ["T624"],
               "shield": ["T001"] * 5},
              {"hand": ["T1507"],
               "mana": ["T1507", "T1507", "T1507", "T1507"],
               "shield": ["T001"] * 5},
              filler="T142", deck_size=20)
    _drive_opp_cast(e, pick="T650")
    assert _defns(e, "bz", 0) == ["T624", "dm24ex1-031"]
    assert _defns(e, "graveyard", 0) == ["T650"]


def test_031_put_smaller_when_self_destroyed():
    """実カード: 自身（コスト6）が破壊された時も誘発し、
    T624（コスト2）を墓地から出す。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm24ex1-031"], "graveyard": ["T624"],
               "shield": ["T001"] * 5},
              {"hand": ["T1507"],
               "mana": ["T1507", "T1507", "T1507", "T1507"],
               "shield": ["T001"] * 5},
              filler="T142", deck_size=20)
    _drive_opp_cast(e)
    assert _defns(e, "bz", 0) == ["T624"]
    assert _defns(e, "graveyard", 0) == ["dm24ex1-031"]
