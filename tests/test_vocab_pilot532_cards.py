"""第532弾の実カード parse テスト: saver_race_grant 1件。

- dm24ex4-020 守護地龍 ザノウハウ（T1417 と同形。新規登録。
  alias 2件: dm24ex4-chosec007 / dm24ex4-sec007）

登録形は FORM_ZANOHAU と一致すること（source を除く）。
"""

import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules, find  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402

TABLES = load_tables()

ROOT = Path(__file__).resolve().parents[1]
CONV = ROOT / "data/cards/converted.yaml"
REJ = ROOT / "data/cards/raw/rejects.jsonl"

ZANO = "dm24ex4-020"
R = full_rules()

_SAVER = {
    "kind": "replace", "optional": True,
    "when": {"event": "move", "to": "graveyard", "reason": "destroy",
             "subject": {"owner": "you",
                         "filter": {"races": ["スノーフェアリー"]},
                         "other": True}},
    "instead": [{"op": "move",
                 "select": {"ref": "self", "count": 1},
                 "to": "graveyard", "reason": "destroy"}],
}

FORM_ZANOHAU = {
    "id": ZANO, "name": "守護地龍 ザノウハウ",
    "types": ["creature"], "civs": ["water", "nature"],
    "cost": 8, "power": 12000,
    "races": ["ジャイアント・ドラゴン", "スノーフェアリー"], "mana": 1,
    "text": "シンパシー：スノーフェアリー（自分のスノーフェアリー１つにつき、このクリーチャーの召喚コストを１少なくする。ただしコストは０以下にはならない）\nマッハファイター\nT・ブレイカー\nこのクリーチャーが出た時、カードを３枚まで引く。\n自分のスノーフェアリー・クリーチャーすべてに「セイバー：スノーフェアリー」を与える。（自分のスノーフェアリーが破壊される時、「セイバー：スノーフェアリー」を持つクリーチャーをかわりに破壊してもよい）",
    # 登録形は partial の既存能力（マッハファイター誘発）が先頭に来る順序
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                 "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {
                                        "races": ["スノーフェアリー"]}}}}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "repeat", "times": 3,
              "body": [{"op": "may",
                        "body": [{"op": "draw", "count": 1}]}]}]},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"],
                                "races": ["スノーフェアリー"]}},
         "mod": {"gain": [_SAVER]}},
    ],
    "keywords": ["triple_breaker"],
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_form_matches_registered():
    card = _registered(ZANO)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_ZANOHAU
    assert card["source"]["official"] == ZANO
    assert set(card["source"].get("aliases", [])) == {
        "dm24ex4-chosec007", "dm24ex4-sec007"}
    assert ZANO not in REJ.read_text()


def test_parse_card_ok():
    card = _registered(ZANO)
    parsed = parse_card({k: v for k, v in card.items()
                         if k != "source"}, TABLES)
    assert parsed.id == ZANO
    assert len(parsed.abilities) == 5   # triple_breaker の static 展開を含む


def test_real_zanohau_grants_saver():
    """実カード: 場のスノーフェアリー（ザノウハウ自身）1体で
    手札のザノウハウのシンパシーが効くことを chars で確認する。
    セイバー付与の実挙動は第532弾本体（T1417/T1418）で検証済み。"""
    e = scenario.build(R, {"p0": {
        "bz": [ZANO], "hand": [ZANO],
        "deck": ["T001"] * 10}, "p1": {}, "filler": "T001", "seed": 532})
    hand_cid = next(c for c in e.zlist("hand", 0)
                    if e.s.cards[c].defn == ZANO)
    # 場のスノーフェアリー（ザノウハウ自身）1体でコスト −1
    assert e.chars(hand_cid)["pay_cost"] == 7
