"""第535弾の実カード parse テスト: w_sympathy 2件（家族解消）。

- dm26sd1-p001 天風のゲイル・ヴェスパー（T1423 と同形。新規登録。
  alias 3件は自動付与、独立 rejects 行なし）
- dm26rp3-006 煌風逆夢 サヴェスヴァーク（T1424 と同形。新規登録。
  登録形は partial の既存能力＝マッハファイター誘発が先頭に来る並び）

登録形は各 FORM と一致すること（source を除く）。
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

GAIL = "dm26sd1-p001"
VARK = "dm26rp3-006"
R = full_rules()

_COUNT_GAIL = {"zone": "bz", "owner": "you",
               "filter": {"types": ["creature"], "power_ge": 12000}}
_COUNT_VARK = {"bundle_of": {"zone": "shield", "owner": "you"},
               "filter": {"face_up": True}}

FORM_GAIL = {
    "id": GAIL, "name": "天風のゲイル・ヴェスパー",
    "types": ["creature"], "civs": ["nature"], "cost": 10, "mana": 1,
    "text": ("W・シンパシー：自分のパワー12000以上のクリーチャー"
             "（このカードの実行コストを、自分のパワー12000以上の"
             "クリーチャー１体につき２少なくする。ただしコストは"
             "０以下にならない）\n"
             "T・ブレイカー（このクリーチャーはシールドを３つブレイクする）\n"
             "自分の手札にあるクリーチャーすべてに"
             "「W・シンパシー：自分のパワー12000以上のクリーチャー」を与える。"),
    "power": 12000, "races": ["グランセクト"],
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"cost": {"amount": -2, "count": _COUNT_GAIL}}},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"cost": {"amount": -2, "count": _COUNT_GAIL}}},
    ],
}

FORM_VARK = {
    "id": VARK, "name": "煌風逆夢 サヴェスヴァーク",
    "types": ["creature"], "civs": ["light", "nature"], "cost": 9,
    "mana": 1,
    "text": ("W・シンパシー：自分のシールドゾーンにある表向きのカード"
             "（このカードの実行コストを、自分のシールドゾーンにある"
             "表向きのカード１枚につき２少なくする。ただしコストは"
             "１以下にならない）\n"
             "EXライフ　マッハファイター　T・ブレイカー\n"
             "このクリーチャーが攻撃する時、自分の山札の上から２枚を"
             "表向きにする。その中から１枚を表向きでシールド化し、"
             "もう１枚をマナゾーンに置く。\n"
             "カードが表向きで自分のシールドゾーンに置かれた時、"
             "カードを１枚引いてもよい。\n"
             "自分の手札にあるクリーチャーすべてに"
             "「W・シンパシー：自分のシールドゾーンにある表向きのカード」"
             "を与える。"),
    "power": 12000,
    "races": ["ディスペクター", "マスター・ドラゴン", "メタリカ",
              "グランセクト"],
    "keywords": ["ex_life", "triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                  "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"cost": {"amount": -2, "count": _COUNT_VARK},
                 "cost_min": 1}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 2,
                         "look": True, "count": "all"},
              "as": "pile"},
             {"op": "choose",
              "select": {"ref": "pile", "count": 1}, "as": "a"},
             {"op": "move",
              "select": {"ref": "a", "count": "all"},
              "to": "shield", "reason": "put", "face_up": True},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "mana", "reason": "put"}]},
        {"kind": "trigger",
         "when": {"event": "move", "subject": {"owner": "you"},
                  "to": "shield", "face_up": True},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"cost": {"amount": -2, "count": _COUNT_VARK},
                 "cost_min": 1}},
    ],
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_form_matches_registered_gail():
    card = _registered(GAIL)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_GAIL
    assert card["source"]["official"] == GAIL
    assert set(card["source"].get("aliases", [])) == {
        "dm26sd1-p001star", "dmrp03-s09", "dmrp22-tr5"}
    assert GAIL not in REJ.read_text()


def test_form_matches_registered_vark():
    card = _registered(VARK)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_VARK
    assert card["source"]["official"] == VARK
    assert VARK not in REJ.read_text()


def test_parse_card_ok():
    for cid, n_ab in ((GAIL, 2), (VARK, 5)):
        card = _registered(cid)
        assert len(card["abilities"]) == n_ab
        parsed = parse_card({k: v for k, v in card.items()
                             if k != "source"}, TABLES)
        assert parsed.id == cid


def test_real_gail_grant_reduces_hand_creature():
    """実カード: ゲイルが場にいる間、手札のクリーチャーは
    パワー12000以上の自軍1体につき2軽減を受ける（ゲイル自身も数える）。"""
    e = scenario.build(R, {
        "p0": {"bz": [GAIL], "hand": ["T1425"]},
        "p1": {"bz": []},
        "filler": "T001", "seed": 535})
    hand = next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == "T1425")
    assert e.chars(hand)["pay_cost"] == 3


def test_real_vark_sympathy_counts_face_up_shields():
    """実カード: サヴェスヴァークは表向きシールド2枚で 9→5。"""
    e = scenario.build(R, {
        "p0": {"hand": [VARK], "shield": ["T001", "T002"]},
        "p1": {"bz": []},
        "filler": "T001", "seed": 535})
    for c in e.zlist("shield", 0):
        e.s.cards[c].face_up = True
    hand = next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == VARK)
    assert e.chars(hand)["pay_cost"] == 5
