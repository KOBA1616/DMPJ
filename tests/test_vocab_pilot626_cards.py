"""第626弾 battle_win_while_attacking の実カードテスト。
dmx06-s01《ガイアール・アバレ・カイザー》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot626.py）とは別 invocation
で実行すること。登録形は提出形と一致（source 以外）。
実挙動は T1551 型と同形で、実カードで攻撃勝利の誘発と
防御勝利の不発を確認する。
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

TEXT_001 = ("自分のハンターが攻撃してバトルに勝った時、このクリーチャーを"
            "アンタップし、相手のシールドをひとつ選ぶ。相手はそのシールドを"
            "自身の手札に加える。\n"
            "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)")

FORM_001 = {
    "id": "dmx06-s01", "name": "ガイアール・アバレ・カイザー",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 7000,
    "races": ["レッド・コマンド・ドラゴン", "ハンター"],
    "mana": 1, "text": TEXT_001,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_win",
                  "subject": {"owner": "you",
                              "filter": {"races": ["ハンター"]}},
                  "attacking": True},
         "effect": [
             {"op": "untap", "select": {"ref": "self"}},
             {"op": "move",
              "select": {"zone": "shield", "owner": "opp",
                         "count": 1},
              "to": "hand", "reason": "return"}]},
    ],
    "keywords": ["double_breaker"],
}

KAISER = "dmx06-s01"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot626_cards_parse(rules):
    d = find(CONV, KAISER)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_001
    parse_card(d, TABLES)
    assert find(REAL_Y, KAISER) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400, on_decision=None):
    state = {"attacked": 0, "choose_cards": 0}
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


def test_pilot626_cards_attacking_win_fires(rules):
    """実カード: 攻撃してバトルに勝つと誘発し、アンタップされ、
    相手のシールドが1枚手札へ移る。"""
    e = setup(rules, {"bz": [KAISER], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, KAISER)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, KAISER, "T001"),),
                stop=lambda e: _in_zone(e, "hand", 1, "T001")
                and len(e.zlist("shield", 1)) == 4)
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert not e.s.cards[_bz_cid(e, 0, KAISER)].tapped
    assert len(e.zlist("shield", 1)) == 4
    assert len(e.zlist("hand", 1)) == 1


def test_pilot626_cards_defending_win_no_fire(rules):
    """実カード対照: 防御側としてバトルに勝っても誘発しない。
    シールド選択が出ず、相手のシールドは5枚のまま。"""
    e = setup(rules, {"bz": [KAISER], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1

    def _tap_kaiser(e, d):
        if e.s.turn == 2 and d["kind"] == "charge" and d.get("player") == 1:
            e.s.cards[_bz_cid(e, 0, KAISER)].tapped = True

    st = _drive(e, attack_plan=((1, "T001", KAISER),),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"),
                on_decision=_tap_kaiser)
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert st["choose_cards"] == 0
    assert len(e.zlist("shield", 1)) == 5
    assert len(e.zlist("hand", 1)) == 1  # ターン2開始のドロー分のみ
