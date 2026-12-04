"""第625弾 free_cast_trigger の実カードテスト。
dmrp12-055《轟怒プレスユー》の登録形照合と実挙動。プロトテスト
（tests/test_vocab_pilot625.py）とは別 invocation
で実行すること。登録形は提出形と一致（source 以外）。実挙動は
T1550 型と同形で、実カードで2回目の攻撃の無料唱えを確認する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

TEXT_055 = ("自分の火のクリーチャーが攻撃する時、それがそのターンはじめての"
            "攻撃でなければ、この呪文をコストを支払わずに唱えてもよい。\n"
            "相手のパワー4000以下のクリーチャーを１体破壊する。")

FORM_055 = {
    "id": "dmrp12-055", "name": "轟怒プレスユー",
    "types": ["spell"], "civs": ["fire"],
    "cost": 2, "mana": 1, "text": TEXT_055,
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["fire"]}}},
         "if": {"cmp": [{"turn_count": {"kind": "attack"}}, ">", 1]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "play_free",
                   "select": {"ref": "self", "count": 1}}]}]},
    ],
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"],
                               "power_le": 4000},
                    "count": 1}},
    ],
}

SPELL = "dmrp12-055"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot625_cards_parse(rules):
    d = find(CONV, SPELL)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_055
    parse_card(d, TABLES)
    assert find(REAL_Y, SPELL) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, attacks=(), yes_plan=(), stop=None, limit=400):
    """attacks の順にプレイヤーを攻撃する。yes_no は出現順に
    yes_plan で答える。チャージとメインは常に pass。"""
    state = {"yes_no": 0, "attacked": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and state["attacked"] < len(attacks):
            want = f"attack:{attacks[state['attacked']]}:player"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            want = yes_plan[state["yes_no"]] \
                if state["yes_no"] < len(yes_plan) else True
            state["yes_no"] += 1
            e.answer([keys.index("yes" if want else "no")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot625_cards_second_attack_casts_free(rules):
    """実カード: 2回目の攻撃で誘発し、受けると手札から無料で
    唱えられ、相手のパワー2000クリーチャーが破壊される。"""
    e = setup(rules, {"bz": ["T005", "T005"], "hand": [SPELL],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, attacks=("T005", "T005"), yes_plan=(True,),
                stop=lambda e: _in_zone(e, "graveyard", 0, SPELL))
    assert st["attacked"] == 2
    assert st["yes_no"] == 1
    assert _in_zone(e, "graveyard", 0, SPELL)
    assert not _in_zone(e, "bz", 1, "T001")


def test_pilot625_cards_first_attack_no_trigger(rules):
    """実カード対照: 1回目の攻撃だけでは誘発しない。"""
    e = setup(rules, {"bz": ["T005", "T005"], "hand": [SPELL],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, attacks=("T005",),
                stop=lambda e: e.s.turn >= 2)
    assert st["attacked"] == 1
    assert st["yes_no"] == 0
    assert _in_zone(e, "hand", 0, SPELL)
    assert _in_zone(e, "bz", 1, "T001")
