"""第530弾の実カード parse テスト: evolve_from_hand_onto_self 1件。

- dm22bd2-003 エヴォ・ルピア（T1414 と同形。alias 4件:
  dm22ex1-cho18 / dmbd15-008 / dmrp19-a17 / dmrp19-b17）

登録形は FORM_LUPIA と一致すること（source を除く）。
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

LUPIA = "dm22bd2-003"
ONI = "dmrp22-065"         # カマキリ変怪 ＜マンティス.鬼＞（進化、火文明から進化可）
R = full_rules()

FORM_LUPIA = {
    "id": LUPIA, "name": "エヴォ・ルピア",
    "types": ["creature"], "civs": ["light", "water", "fire"],
    "cost": 4, "power": 4000, "races": ["ファイアー・バード"], "mana": 1,
    "text": "このクリーチャーが出た時、カードを１枚引く。その後、このクリーチャーから進化できるコスト５以下のクリーチャーを１体、自分の手札からこの上に置いてもよい。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "draw", "count": 1},
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "cost_le": 5,
                                         "evolves_from": "self"},
                              "count": 1},
                   "as": "p"},
                  {"op": "move",
                   "select": {"ref": "p", "count": "all"},
                   "to": "bz", "reason": "put", "stack_evo": True,
                   "evo_source": {"ref": "self"}}]}]},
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
    assert LUPIA not in rej_ids
    a = _registered(LUPIA)
    assert {k: v for k, v in a.items() if k != "source"} == FORM_LUPIA
    assert a["source"].get("aliases") == [
        "dm22ex1-cho18", "dmbd15-008", "dmrp19-a17", "dmrp19-b17"]


def test_parse_converted_form():
    parse_card(FORM_LUPIA, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def test_real_lupia_draws_and_stacks_real_evolution():
    e = scenario.build(R, {
        "p0": {"hand": [LUPIA, ONI],
               "mana": ["T004", "T003", "T005", "T001"],
               "deck": ["T001"] * 10},
        "p1": {},
        "filler": "T001", "seed": 560})
    for _ in range(600):
        if _in_zone(e, "bz", 0, ONI):
            break
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind == "main" and f"play:{LUPIA}" in keys:
            e.answer([keys.index(f"play:{LUPIA}")])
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
    top = _cid(e, "bz", 0, ONI)
    assert [e.s.cards[c].defn for c in e.s.cards[top].under] == [LUPIA]
