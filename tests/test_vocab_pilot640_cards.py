"""第640弾 attack_time_power_comparison_trigger の実カードテスト。
dm24bd6-040《調和と暴動の混乱》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot640.py）とは別 invocation
で実行すること。登録形は提出形と一致（source.aliases 1件は
dmrp18-027）。
実挙動は T1565 型と同形で、実カードで次を確認する。
- 唱えると山札の上から1枚がシールド化される
- 自分の攻撃時に攻撃者よりパワーの小さい相手クリーチャーを破壊する
- 攻撃者より小さい相手クリーチャーがいない時は破壊しない
- 呪文を使わなければ何も起きない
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

CARD = "dm24bd6-040"

TEXT_040 = ("S・トリガー\n自分の山札の上から１枚目をシールド化する。\n"
            "このターン、クリーチャーが攻撃する時、そのクリーチャーより"
            "パワーが小さい相手のクリーチャーを１体選び、破壊する。")

FORM_040 = {
    "id": CARD, "name": "調和と暴動の混乱",
    "types": ["spell"], "civs": ["light", "darkness", "fire"],
    "cost": 5, "mana": 1, "keywords": ["s_trigger"],
    "text": TEXT_040,
    "spell": [
        {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "shield", "reason": "charge"},
        {"op": "delayed_trigger",
         "when": {"event": "attack",
                  "subject": {"filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "event.subject"}},
                                        -1]}},
                         "count": 1},
              "as": "victim"},
             {"op": "destroy", "select": {"ref": "victim"}},
         ],
         "once": False},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot640_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_040
    assert d["source"]["aliases"] == ["dmrp18-027"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), victims=(), stop=None, cast=True,
           limit=600):
    state = {"cast": False, "attacked": 0, "victim_i": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main":
            play = next((k for k in keys if k.startswith(f"play:{CARD}")),
                        None)
            if cast and play is not None and not state["cast"]:
                state["cast"] = True
                e.answer([keys.index(play)])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            want = victims[state["victim_i"]] \
                if state["victim_i"] < len(victims) else None
            state["victim_i"] += 1
            idx = next((i for i, k in enumerate(keys)
                        if want is not None and want in k), 0)
            e.answer([idx])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    e.answer([keys.index(want)])
                    state["attacked"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_shields":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _setup(e_rules, opp_bz, opp_tapped=()):
    e = setup(e_rules,
              {"hand": [CARD],
               "mana": ["T004", "T004", "T053", "T053", "T143"],
               "bz": ["T142", "T143"], "shield": ["T001"] * 5},
              {"bz": opp_bz, "shield": ["T001"] * 5},
              filler="T001")
    for defn in opp_tapped:
        e.s.cards[_bz_cid(e, 1, defn)].tapped = True
    return e


def test_pilot640_cards_shield_charge_and_destroy(rules):
    """実カード: 唱えるとシールド化され、自分の攻撃時に攻撃者より
    パワーの小さい相手クリーチャーを破壊する（2回発火）。"""
    e = _setup(rules, ["T001", "T002"], opp_tapped=["T001", "T002"])
    deck_before = len(e.zlist("deck", 0))
    st = _drive(e, attack_plan=((0, "T142", "player"),
                                (0, "T143", "player")),
                victims=("T001", "T002"),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001")
                and _in_zone(e, "graveyard", 1, "T002"))
    assert st["cast"]
    assert st["attacked"] == 2
    assert len(e.zlist("shield", 0)) == 6
    assert len(e.zlist("deck", 0)) == deck_before - 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "graveyard", 1, "T002")


def test_pilot640_cards_no_smaller_no_destroy(rules):
    """実カード: 攻撃者より小さい相手クリーチャーがいない時は
    破壊しない。"""
    e = _setup(rules, ["T143"], opp_tapped=["T143"])
    st = _drive(e, attack_plan=((0, "T142", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4)
    assert st["cast"]
    assert st["attacked"] == 1
    assert _in_zone(e, "bz", 1, "T143")
    assert not _in_zone(e, "graveyard", 1, "T143")


def test_pilot640_cards_no_spell_no_destroy(rules):
    """実カード: 呪文を使わなければ攻撃しても破壊しない。"""
    e = _setup(rules, ["T001", "T002"], opp_tapped=["T001", "T002"])
    st = _drive(e, attack_plan=((0, "T142", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4,
                cast=False)
    assert not st["cast"]
    assert st["attacked"] == 1
    assert _in_zone(e, "bz", 1, "T001")
    assert _in_zone(e, "bz", 1, "T002")
