"""第530弾: evolve_from_hand_onto_self（dm22bd2-003 エヴォ・ルピア）。

第529弾と同一機構（第337弾 choose＋move stack_evo／evolves_from: self）。
CIP: 1ドロー＋手札から進化できるクリーチャー（cost≤5）を上に置く。
"""

from tests.conftest import setup
from dmsim.base.workspace import load_rules


def _rules():
    return load_rules()


def _keys(d):
    return [o["key"] for o in d["options"]]


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def _drive(e, stop, play_defn=None):
    for _ in range(600):
        if stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind == "main" and play_defn \
                and f"play:{play_defn}" in keys:
            e.answer([keys.index(f"play:{play_defn}")])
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


def test_pilot530_proto_parse():
    t = _rules().cards["T1414"]
    assert len(t.abilities) == 1
    eff = t.abilities[0]["effect"]
    assert eff[0] == {"op": "draw", "count": 1}
    mv = eff[1]["body"][1]
    assert mv["stack_evo"] is True and mv["evo_source"] == {"ref": "self"}


def test_t1414_draws_then_stacks_from_hand():
    e = setup(_rules(), {
        "hand": ["T1414", "T792"],
        "mana": ["T004", "T003", "T005", "T001"],
        "deck": ["T001"] * 10}, {})
    hand0 = len(e.zlist("hand", 0))
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, "T792"),
           play_defn="T1414")
    top = e.s.cards[_cid(e, "bz", 0, "T792")]
    assert [e.s.cards[c].defn for c in top.under] == ["T1414"]
    # 出した分 −1、ドロー +1、重ねた分 −1
    assert len(e.zlist("hand", 0)) == hand0 - 1


def test_t1414_non_evolving_creature_not_offered():
    e = setup(_rules(), {
        "hand": ["T1414", "T057"],
        "mana": ["T004", "T003", "T005", "T001"],
        "deck": ["T001"] * 10}, {})
    _drive(e, stop=lambda e: e.s.turn >= 2, play_defn="T1414")
    assert _in_zone(e, "bz", 0, "T1414")
    assert _in_zone(e, "hand", 0, "T057")
    assert not _in_zone(e, "bz", 0, "T057")
