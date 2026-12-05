"""第533弾の実カード parse テスト: lose_protection 2件（家族解消）。

- dm24ex3-tf01 ジャッジCREWニー（T1419 と同形。新規登録。
  alias 2件: dm24rp3-t01 / dmex08-098 は自動付与、独立 rejects 行なし）
- dm25-003 剛勇王機フルメタル・レモン（T1420 と同形。新規登録）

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

CREW = "dm24ex3-tf01"
LEMON = "dm25-003"
R = full_rules()

FORM_CREW = {
    "id": CREW, "name": "ジャッジCREWニー",
    "types": ["creature"], "civs": [], "cost": 3,
    "power": 3000, "races": ["ジョーカーズ"], "mana": 1,
    "abilities": [
        {"kind": "static", "no_lose": {"non_attack_only": True}},
        {"kind": "static",
         "no_lose": {"non_attack_only": True, "player": "opp"}},
    ],
    "text": "すべてのプレイヤーは、クリーチャーで攻撃する以外の方法でゲームに勝たず、負けない。",
}

FORM_LEMON = {
    "id": LEMON, "name": "剛勇王機フルメタル・レモン",
    "types": ["creature"], "civs": ["light", "water", "nature"], "cost": 3,
    "power": 1000, "races": ["グレートメカオー", "ワイルド・ベジーズ"],
    "mana": 1,
    "tap_entry": True,
    "abilities": [
        {"kind": "replace", "optional": True,
         "when": {"event": "lose", "reason": "direct_attack"},
         "instead": [
             {"op": "move",
              "select": {"zone": "deck", "owner": "you", "from_top": 10},
              "to": "graveyard", "reason": "put"}]},
    ],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "相手のクリーチャーの攻撃によって、相手がゲームに勝つ時、かわりに自分の山札の上から"
             "10枚を墓地に置いてもよい。そうした場合、相手はゲームに勝たない。"),
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_form_matches_registered_crew():
    card = _registered(CREW)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_CREW
    assert card["source"]["official"] == CREW
    assert set(card["source"].get("aliases", [])) == {
        "dm24rp3-t01", "dmex08-098"}
    assert CREW not in REJ.read_text()


def test_form_matches_registered_lemon():
    card = _registered(LEMON)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_LEMON
    assert card["source"]["official"] == LEMON
    assert LEMON not in REJ.read_text()


def test_parse_card_ok():
    for cid, n_ab in ((CREW, 2), (LEMON, 1)):
        card = _registered(cid)
        parsed = parse_card({k: v for k, v in card.items()
                             if k != "source"}, TABLES)
        assert parsed.id == cid
        assert len(parsed.abilities) == n_ab


def test_real_crew_blocks_deck_out_for_both_players():
    """実カード: CREWニーがいる間、相手は山札切れで負けない。"""
    e = scenario.build(R, {
        "p0": {"bz": [CREW]},
        "p1": {"bz": ["T001"], "deck": []},
        "filler": "T001", "seed": 533, "deck_exact": [False, True]})
    for _ in range(200):
        if e.s.result is not None or e.s.turn >= 5:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert e.s.result is None
    assert e.zlist("deck", 1) == []
