"""第527弾の実カード parse テスト: dg_field 家族2件。

- dm26ex3-041 DG-パルテノン ～龍の創り出される地～
  （partial の骨格＋CIP ドローと both: true の出場／詠唱制限を
  T1408 と同形で構築。alias 4件: dm23ex2-041 /
  dm25ex2-cho024 / dmex12-023 / dmex17-048 が畳み込まれた）
- dmrp02-002 プランDG（partial の骨格。types は partial の
  [] を [field] にそろえ、ターン終了誘発を T1409 と同形で構築）

登録形は FORM_PARTHENON / FORM_PLAN と一致すること（source を除く）。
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

PARTHENON = "dm26ex3-041"
PLAN = "dmrp02-002"
R = full_rules()

FORM_PARTHENON = {
    "id": PARTHENON, "name": "DG-パルテノン ～龍の創り出される地～",
    "types": ["field"], "civs": [], "cost": 2, "mana": 1,
    "text": "このDGフィールドが出た時、カードを１枚引く。\nプレイヤーは、各ターン、クリーチャーを３体までしか出せない。\nプレイヤーは、各ターン、呪文を３回までしか唱えられない。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "draw", "count": 1}]},
        {"kind": "static", "enter_limit": {"count": 3, "both": True}},
        {"kind": "static", "cast_limit": {"count": 3, "both": True}},
    ],
}

FORM_PLAN = {
    "id": PLAN, "name": "プランDG",
    "types": ["field"], "civs": ["zero"], "cost": 6, "mana": 1,
    "text": "自分のターンの終わりに、自分の山札の上から１枚目を表向きにし、手札に加える。その後、そのカードよりコストが小さいクリーチャーを１体、自分の手札からバトルゾーンに出してもよい。出さなければ、自分のシールドを１つ墓地に置く。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_end"}, "if": {"is_turn": "you"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 1,
                         "look": True, "count": 1},
              "as": "t"},
             {"op": "move", "select": {"ref": "t"}, "to": "hand",
              "reason": "put", "as": "t"},
             {"op": "may",
              "body": [{"op": "move",
                        "select": {"zone": "hand", "owner": "you",
                                   "filter": {
                                       "types": ["creature"],
                                       "cost_le": {
                                           "sum": [{"cost_of": "t"},
                                                   {"mul": [-1, 1]}]}},
                                   "count": 1},
                        "to": "bz", "reason": "put", "as": "played"}]},
             {"op": "if",
              "cond": {"not": {"exists": {"ref": "played"}}},
              "then": [{"op": "move",
                        "select": {"zone": "shield", "owner": "you",
                                   "count": 1},
                        "to": "graveyard", "reason": "put"}]}]},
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
    for cid, form in ((PARTHENON, FORM_PARTHENON), (PLAN, FORM_PLAN)):
        assert cid not in rej_ids
        a = _registered(cid)
        assert {k: v for k, v in a.items() if k != "source"} == form
    src = _registered(PARTHENON)["source"]
    assert src.get("aliases") == ["dm23ex2-041", "dm25ex2-cho024",
                                  "dmex12-023", "dmex17-048"]


def test_parse_converted_forms():
    for form in (FORM_PARTHENON, FORM_PLAN):
        parse_card(form, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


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


def test_real_parthenon_limits_both_players():
    """実カード: 両プレイヤーに cast_limit 3、自ターンには
    enter_limit 3 が自分へも効き、4体目が出せない。"""
    e = scenario.build(R, {
        "p0": {"bz": [PARTHENON], "hand": ["T001"] * 4,
               "mana": ["T001"] * 8},
        "p1": {},
        "filler": "T001", "seed": 538})
    assert e._cast_limit(0) == 3
    assert e._cast_limit(1) == 3
    assert e._enter_limit(0) == 3
    plays = _drive(e, stop=lambda e: e.s.turn >= 2, play_defn="T001")
    assert plays == 3
    assert _in_zone(e, "hand", 0, "T001")


def test_real_plan_puts_cheaper_creature():
    """実カード: ターン終了時に上の T397 を手札に加え、
    安い T277 を出す。シールドは減らない。"""
    e = scenario.build(R, {
        "p0": {"bz": [PLAN], "hand": ["T277"],
               "deck": ["T397", "T001", "T001"]},
        "p1": {},
        "filler": "T001", "seed": 539})
    z = e.s.zones["deck"][0]
    cid = next(c for c in z if e.s.cards[c].defn == "T397")
    z.remove(cid)
    z.insert(0, cid)
    shields = len(e.zlist("shield", 0))
    _drive(e, stop=lambda e: e.s.turn >= 2)
    assert _in_zone(e, "hand", 0, "T397")
    assert _in_zone(e, "bz", 0, "T277")
    assert len(e.zlist("shield", 0)) == shields
