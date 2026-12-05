"""第628弾 battle_lose の実カードテスト。
dmr15-005《連鎖類転生目 ブロントヴェノム》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot628.py）とは別 invocation
で実行すること。登録形は提出形と一致（source 以外）。
実挙動は T1553 型と同形で、実カードで破壊誘発と
バトル敗北誘発を確認する。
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

TEXT_005 = ("W・ブレイカーこのクリーチャーまたは自分の他の自然のドラゴンが"
            "破壊された時、そのクリーチャーよりコストが小さいクリーチャーを"
            "１体、自分のマナゾーンからバトルゾーンに出してもよい。この"
            "クリーチャーが、このクリーチャーよりパワーの大きいクリーチャー"
            "とのバトルに負けた時、相手クリーチャーを持ち主のマナゾーンに置く。")

FORM_005 = {
    "id": "dmr15-005", "name": "連鎖類転生目 ブロントヴェノム",
    "types": ["creature"], "civs": ["nature"],
    "cost": 8, "power": 7000,
    "races": ["ジュラシック・コマンド・ドラゴン"],
    "mana": 1, "text": TEXT_005,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["nature"],
                                         "race_has": "ドラゴン"}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "mana", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "cost_le": {"sum": [
                                             {"cost_of": "event.subject"},
                                             -1]}},
                              "count": 1},
                   "to": "bz", "reason": "put"}]}]},
        {"kind": "trigger",
         "when": {"event": "battle_lose", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"ref": "event.opponent"},
              "to": "mana", "reason": "put"}]},
    ],
    "keywords": ["double_breaker"],
}

VENOM = "dmr15-005"
GIANT = "T142"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot628_cards_parse(rules):
    d = find(CONV, VENOM)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_005
    parse_card(d, TABLES)
    assert find(REAL_Y, VENOM) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400,
           on_decision=None, may_answer="yes"):
    state = {"attacked": 0, "choose_cards": 0, "may": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if on_decision:
            on_decision(e, d)
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and state["attacked"] < len(attack_plan):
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
            state["may"] += 1
            e.answer([keys.index(may_answer)])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            e.answer([0])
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


def test_pilot628_cards_destroy_trigger_other_dragon(rules):
    """実カード: 他の自然ドラゴンが破壊されると誘発し、マナから
    コストの小さいクリーチャーを出せる。"""
    e = setup(rules, {"bz": [VENOM, VENOM], "mana": ["T001"],
                      "shield": ["T001"] * 5},
              {"bz": [GIANT], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, GIANT)].entered_turn = -1

    def _tap_target(e, d):
        if e.s.turn == 2 and d["kind"] == "charge" and d.get("player") == 1:
            e.s.cards[_bz_cid(e, 0, VENOM)].tapped = True

    st = _drive(e, attack_plan=((1, GIANT, VENOM),),
                stop=lambda e: _in_zone(e, "bz", 0, "T001")
                and _in_zone(e, "mana", 1, GIANT),
                on_decision=_tap_target)
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 0, VENOM)
    assert _in_zone(e, "bz", 0, VENOM)
    assert _in_zone(e, "bz", 0, "T001")
    assert _in_zone(e, "mana", 1, GIANT)
    assert st["may"] >= 1


def test_pilot628_cards_battle_lose_self(rules):
    """実カード: 自らバトルに負けると相手クリーチャーを
    持ち主のマナへ移す。may を断ればマナは動かない。"""
    e = setup(rules, {"bz": [VENOM], "mana": ["T001"],
                      "shield": ["T001"] * 5},
              {"bz": [GIANT], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, GIANT)].entered_turn = -1

    def _tap_target(e, d):
        if e.s.turn == 2 and d["kind"] == "charge" and d.get("player") == 1:
            e.s.cards[_bz_cid(e, 0, VENOM)].tapped = True

    st = _drive(e, attack_plan=((1, GIANT, VENOM),),
                stop=lambda e: _in_zone(e, "graveyard", 0, VENOM)
                and _in_zone(e, "mana", 1, GIANT),
                on_decision=_tap_target, may_answer="no")
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 0, VENOM)
    assert _in_zone(e, "mana", 1, GIANT)
    assert _in_zone(e, "mana", 0, "T001")
    assert st["may"] >= 1
