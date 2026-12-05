"""第641弾 trigger_power_comparison_with_subject の実カードテスト。
dm14-038《クイック・アボガド》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot641.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1566 型と同形で、実カードで次を確認する。
- 自分よりパワーの大きい他のクリーチャーが出ると自分がマナへ行く
- 同じパワー・小さいパワーでは発火しない
- 相手の大きいクリーチャーが出た時も発火する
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

CARD = "dm14-038"

TEXT_038 = ("パワーがこのクリーチャーより大きい他のクリーチャーが"
            "バトルゾーンに出た時、このクリーチャーを自分のマナゾーン"
            "に置く。")

FORM_038 = {
    "id": CARD, "name": "クイック・アボガド",
    "types": ["creature"], "civs": ["nature"],
    "cost": 2, "power": 3000, "races": ["ワイルド・ベジーズ"],
    "mana": 1, "text": TEXT_038,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"other": True,
                              "filter": {"types": ["creature"],
                                         "power_ge": {"sum": [
                                             {"power_of": {"ref": "self"}},
                                             1]}}}},
         "effect": [{"op": "move", "select": {"ref": "self"},
                     "to": "mana", "reason": "put"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot641_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_038
    assert "aliases" not in d["source"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, summon_plan=(), stop=None, limit=400):
    state = {"summoned": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and state["summoned"] < len(summon_plan):
            p, want_defn = summon_plan[state["summoned"]]
            if d.get("player") == p:
                play = next((k for k in keys
                             if k.startswith(f"play:{want_defn}")), None)
                if play is not None:
                    e.answer([keys.index(play)])
                    state["summoned"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer([0])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot641_cards_bigger_moves_to_mana(rules):
    """実カード: より大きいクリーチャーが出ると自分がマナへ行く。"""
    e = setup(rules,
              {"hand": ["T143"], "mana": ["T143"] * 5,
               "bz": [CARD], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=((0, "T143"),),
                stop=lambda e: _in_zone(e, "mana", 0, CARD))
    assert st["summoned"] == 1
    assert _in_zone(e, "bz", 0, "T143")
    assert _in_zone(e, "mana", 0, CARD)


def test_pilot641_cards_equal_power_no_trigger(rules):
    """実カード: 同じパワーでは発火しない。"""
    e = setup(rules,
              {"hand": ["T004"], "mana": ["T004"] * 3,
               "bz": [CARD], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=((0, "T004"),),
                stop=lambda e: _in_zone(e, "bz", 0, "T004")
                and e.s.turn >= 2)
    assert st["summoned"] == 1
    assert _in_zone(e, "bz", 0, CARD)
    assert not _in_zone(e, "mana", 0, CARD)


def test_pilot641_cards_opponent_bigger_triggers(rules):
    """実カード: 相手の大きいクリーチャーが出た時も発火する。"""
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5},
              {"hand": ["T143"], "mana": ["T143"] * 5,
               "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, summon_plan=((1, "T143"),),
                stop=lambda e: _in_zone(e, "mana", 0, CARD))
    assert st["summoned"] == 1
    assert _in_zone(e, "bz", 1, "T143")
    assert _in_zone(e, "mana", 0, CARD)
