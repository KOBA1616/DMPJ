"""第627弾 attack_trigger_grant の実カードテスト。
promoy14-074《完全攻撃革命》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot627.py）とは別 invocation
で実行すること。登録形は提出形と一致（source 以外）。
実挙動は T1552 型と同形で、実カードでドラゴン攻撃の付与と
非ドラゴン攻撃の不付与を確認する。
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

TEXT_074 = ("このターン、自分のドラゴンが攻撃する時、そのクリーチャーは"
            "パワー+10000を得、バトル中破壊されない。")

FORM_074 = {
    "id": "promoy14-074", "name": "完全攻撃革命",
    "types": ["spell"], "civs": ["fire"],
    "cost": 4, "mana": 1, "text": TEXT_074,
    "spell": [
        {"op": "delayed_trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"race_has": "ドラゴン"}}},
         "effect": [
             {"op": "modify",
              "select": {"ref": "event.subject"},
              "mod": {"power": 10000},
              "duration": "end_of_turn"},
             {"op": "modify",
              "select": {"ref": "event.subject"},
              "mod": {"battle_indestructible": True},
              "duration": "during_attack"}],
         "once": False},
    ],
}

SPELL = "promoy14-074"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot627_cards_parse(rules):
    d = find(CONV, SPELL)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_074
    parse_card(d, TABLES)
    assert find(REAL_Y, SPELL) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attacker, stop=None, limit=400):
    state = {"attacked": 0, "cast": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and f"play:{SPELL}" in keys:
            e.answer([keys.index(f"play:{SPELL}")])
            state["cast"] += 1
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "attack" and state["attacked"] == 0:
            want = f"attack:{attacker}:T001"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot627_cards_dragon_attack_grants(rules):
    """実カード: ドラゴンが攻撃すると誘発し、パワー+10000（17000）
    になってバトルに勝つ。"""
    e = setup(rules, {"bz": ["T1551"], "hand": [SPELL],
                      "mana": ["T005"] * 4, "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, "T1551",
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"))
    assert st["cast"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert e.chars(_bz_cid(e, 0, "T1551"))["power"] == 17000


def test_pilot627_cards_nondragon_attack_no_grant(rules):
    """実カード対照: ドラゴン以外（T005）が攻撃しても誘発せず、
    パワーは3000のままバトルに勝つ。"""
    e = setup(rules, {"bz": ["T005"], "hand": [SPELL],
                      "mana": ["T005"] * 4, "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, "T005",
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"))
    assert st["cast"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert e.chars(_bz_cid(e, 0, "T005"))["power"] == 3000
