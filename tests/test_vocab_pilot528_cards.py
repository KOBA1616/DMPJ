"""第528弾の実カード parse テスト: filter_keyword_pattern_keywords 家族2件。

- dm22bd2-004 その子供、可憐につき（T1410 と同形。alias 4件:
  dmart07-001 / dmbd15-be7 / dmbd15-se4 / dmex08-046 が
  source.aliases に自動付与された）
- dmex03-g03 ビギニング・ザ・メラビート（T1411 と同形。
  alias 2件: dmbd03-003 / promoy16-053）

登録形は FORM_KODOM / FORM_MERA と一致すること（source を除く）。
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

KODOM = "dm22bd2-004"
MERA = "dmex03-g03"
R = full_rules()

FORM_KODOM = {
    "id": KODOM, "name": "その子供、可憐につき",
    "types": ["creature"], "civs": ["light", "water", "fire"],
    "cost": 3, "power": 3500,
    "races": ["ヒューマノイド", "チルドレン"], "mana": 1,
    "text": "自分のコスト４以上のクリーチャーすべてに「スピードアタッカー」を与える。\n相手の進化クリーチャーと、「スピードアタッカー」または「マッハファイター」を持つ相手のクリーチャーは、タップして出る。",
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"], "cost_ge": 4}},
         "mod": {"grant": ["speed_attacker"]}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "opp",
                     "filter": {"any_of": [{"evolution": True},
                                            {"keyword": "speed_attacker"},
                                            {"pattern": "mach_fighter"}]}},
         "mod": {"grant": ["enters_tapped"]}},
    ],
}

FORM_MERA = {
    "id": MERA, "name": "ビギニング・ザ・メラビート",
    "types": ["creature"], "civs": ["fire"], "cost": 6, "power": 5000,
    "races": ["ジョーカーズ"], "mana": 1, "keywords": ["speed_attacker"],
    "text": "スピードアタッカー\nマスター・メラビート：このクリーチャーが召喚によってバトルゾーンに出た時、「J・O・E」能力を持つジョーカーズを１体、自分の手札からバトルゾーンに出してもよい。このターンの終わりに、それを自分の山札の一番下に置く。下に置いたら、カードを１枚引く。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self",
                  "reason": "summon"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "races": ["ジョーカーズ"],
                                         "pattern": "joe"},
                              "count": 1},
                   "to": "bz", "reason": "put", "as": "mera"},
                  {"op": "delayed_trigger",
                   "when": {"event": "turn_end"},
                   "effect": [
                       {"op": "move",
                        "select": {"ref": "mera"}, "to": "deck",
                        "reason": "put", "position": "bottom",
                        "as": "putback"},
                       {"op": "if",
                        "cond": {"exists": {"ref": "putback"}},
                        "then": [{"op": "draw", "count": 1}]}]}]}]},
    ],
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_family_resolved():
    import json
    rej_ids = {json.loads(l)["id"]
               for l in REJ.read_text(encoding="utf-8").splitlines()}
    for cid, form in ((KODOM, FORM_KODOM), (MERA, FORM_MERA)):
        assert cid not in rej_ids
        a = _registered(cid)
        assert {k: v for k, v in a.items() if k != "source"} == form
    assert _registered(KODOM)["source"].get("aliases") == [
        "dmart07-001", "dmbd15-be7", "dmbd15-se4", "dmex08-046"]
    assert _registered(MERA)["source"].get("aliases") == [
        "dmbd03-003", "promoy16-053"]


def test_parse_converted_forms():
    for form in (FORM_KODOM, FORM_MERA):
        parse_card(form, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _drive(e, stop, play_defn=None):
    plays = 0
    for _ in range(600):
        if stop(e):
            return plays
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind == "main" and play_defn \
                and f"play:{play_defn}" in keys:
            e.answer([keys.index(f"play:{play_defn}")])
            plays += 1
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
        elif kind not in ("main", "charge", "attack", "block",
                          "pay_mana"):
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def test_real_mach_fighter_matches_pattern():
    """実カードのマッハファイター（dm22rp1-071 打ち上げパーシモン）は
    pattern: mach_fighter に当たり、pattern: joe には当たらない。"""
    e = scenario.build(R, {
        "p0": {"bz": ["dm22rp1-071", "dm26rp3-070"]}, "p1": {},
        "filler": "T001", "seed": 540})
    mf = _cid(e, "bz", 0, "dm22rp1-071")
    joe = _cid(e, "bz", 0, "dm26rp3-070")
    assert e.filter_match(mf, {"pattern": "mach_fighter"})
    assert not e.filter_match(mf, {"pattern": "joe"})
    assert e.filter_match(joe, {"pattern": "joe"})
    assert not e.filter_match(joe, {"pattern": "mach_fighter"})


def test_real_kodom_makes_opponent_mach_fighter_enter_tapped():
    """実カード: 相手のマッハファイターはタップして出て、
    無地のクリーチャーはアンタップで出る。"""
    e = scenario.build(R, {
        "p0": {"bz": [KODOM]},
        "p1": {"hand": ["dm22rp1-071"], "mana": ["T001"] * 3},
        "filler": "T001", "seed": 541})
    _drive(e, stop=lambda e: _in_zone(e, "bz", 1, "dm22rp1-071"),
           play_defn="dm22rp1-071")
    assert e.s.cards[_cid(e, "bz", 1, "dm22rp1-071")].tapped
    e2 = scenario.build(R, {
        "p0": {"bz": [KODOM]},
        "p1": {"hand": ["T001"], "mana": ["T001"] * 2},
        "filler": "T001", "seed": 542})
    _drive(e2, stop=lambda e: _in_zone(e, "bz", 1, "T001"),
           play_defn="T001")
    assert not e2.s.cards[_cid(e2, "bz", 1, "T001")].tapped


def test_real_merabeat_puts_joe_and_returns():
    """実カード: 召喚すると手札の J・O・E ジョーカーズ（T1346）を
    出せて、ターンの終わりに山札の一番下へ＋1ドロー。"""
    e = scenario.build(R, {
        "p0": {"hand": [MERA, "T1346"], "mana": ["T005"] * 6,
               "deck": ["T001"] * 10},
        "p1": {},
        "filler": "T001", "seed": 543})
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, "T1346"),
           play_defn=MERA)
    hand_after_put = len(e.zlist("hand", 0))
    _drive(e, stop=lambda e: e.s.turn >= 2)
    assert not _in_zone(e, "bz", 0, "T1346")
    deck = e.zlist("deck", 0)
    assert e.s.cards[deck[-1]].defn == "T1346"
    assert len(e.zlist("hand", 0)) == hand_after_put + 1
