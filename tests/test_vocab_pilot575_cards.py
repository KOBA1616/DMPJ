"""語彙パイロット第575弾の実カード parse テスト（ラウンド609で登録）。

tap_event_count 家族:
- dmex09-003 伝説の決闘者: シンパシー：ヒューマノイド、
  アウトレイジ、およびジョーカーズ。スピードアタッカー、
  T・ブレイカー。各ターン、このクリーチャーがはじめてまたは
  ２度目にタップした時、アンタップする。
実挙動は踏み台の proto（T001 / T1442）で固定する。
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
    "id": "dmex09-003", "name": "伝説の決闘者",
    "types": ["creature"], "civs": ["fire"], "cost": 15,
    "power": 15000,
    "races": ["ヒューマノイド", "アウトレイジ", "ジョーカーズ"],
    "mana": 1, "keywords": ["speed_attacker", "triple_breaker"],
    "text": ("シンパシー：ヒューマノイド、アウトレイジ、および"
             "ジョーカーズ（このクリーチャーの召喚コストは、"
             "バトルゾーンにある自分のヒューマノイド、アウトレイジ、"
             "またはジョーカーズ１体につき１少なくなる。ただし"
             "コストは０以下にならない）\n"
             "スピードアタッカー\n"
             "T・ブレイカー\n"
             "各ターン、このクリーチャーがはじめてまたは２度目に"
             "タップした時、アンタップする。"),
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"races": [
                                        "ヒューマノイド",
                                        "アウトレイジ",
                                        "ジョーカーズ"]}}},
                 "cost_min": 0}},
        {"kind": "trigger",
         "when": {"event": "tap", "subject": "self",
                  "ord": {"kind": "tap_by", "le": 2}},
         "effect": [{"op": "untap", "select": {"ref": "self"}}]}],
}


def test_003_registered_form():
    d = find(CONV, "dmex09-003")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _cid(e, defn, p=0):
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].controller == p
                and e.s.cards[c].defn == defn)


def _run(e, on_attack=None, plays=()):
    played = []
    attacks = 0
    first = True
    for _ in range(900):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return played, attacks
        first = False
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            hit = next((p for p in plays
                        if p not in played
                        and f"play:{p}" in keys), None)
            if hit is not None:
                e.answer([keys.index(f"play:{hit}")])
                played.append(hit)
                continue
            e.answer([keys.index("pass")])
        elif d["kind"] == "attack" and d["player"] == 0:
            if on_attack is not None and on_attack(attacks):
                e.answer([keys.index("attack:dmex09-003:player")])
                attacks += 1
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_003_untaps_on_first_and_second_tap_only():
    """実カード: 攻撃でタップするたび、1度目と2度目は
    アンタップし、3度目はアンタップしない。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmex09-003"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 10})
    cid = _cid(e, "dmex09-003")
    tapped_before = []

    def on_attack(n):
        tapped_before.append(e.s.cards[cid].tapped)
        return n < 3

    _, attacks = _run(e, on_attack=on_attack)
    assert attacks == 3
    assert tapped_before == [False, False, False]
    assert e.s.cards[cid].tapped is True


def test_003_sympathy_reduces_cost_per_creature():
    """実カード: 自分の対象種族3体で 15−3＝12。12マナで
    召喚できる。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmex09-003"], "bz": ["dmex09-003"] * 3,
               "mana": ["T1442"] + ["T001"] * 11,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    played, _ = _run(e, plays=("dmex09-003",))
    assert played == ["dmex09-003"]
    assert _defns(e, "bz", 0).count("dmex09-003") == 4
