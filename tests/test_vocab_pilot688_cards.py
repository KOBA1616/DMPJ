# -*- coding: utf-8 -*-
"""第688弾の実カード側: dm39-028《死神人形ベルベル》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（バトル敗北
で破壊され、may に yes で山札の一番下へ行き、墓地の死神盗掘男を
バトルゾーンに出す）。実挙動テストは submit による登録後に通る
（full_rules は converted.yaml から読むため）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm39-028", "name": "死神人形ベルベル",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 3, "power": 2000, "mana": 1,
    "races": ["デスパペット"],
    "text": ("このクリーチャーが破壊された時、墓地から自分の山札の一番下に"
             "置いてもよい。そうした場合、名前に《死神》とある、進化ではない"
             "クリーチャーを１体、自分の墓地からバトルゾーンに出す。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"ref": "self_moved"},
                   "to": "deck", "position": "bottom",
                   "reason": "put", "as": "moved"},
                  {"op": "if",
                   "cond": {"exists": {"ref": "moved"}},
                   "then": [
                       {"op": "choose",
                        "select": {"zone": "graveyard", "owner": "you",
                                   "count": 1,
                                   "filter": {"types": ["creature"],
                                              "evolution": False,
                                              "name_has": "死神"}},
                        "as": "tgt"},
                       {"op": "move",
                        "select": {"ref": "tgt"},
                        "to": "bz", "reason": "put"},
                   ]},
              ]},
         ]},
    ],
    "source": {"official": "dm39-028", "review": "pending"},
}


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive(e, plan, stop, limit=1500):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        if stop(e):
            return d
        plan(d, [o["key"] for o in d["options"]])
        if stop(e):
            return d
    raise AssertionError("plan never stopped")


def _generic(d, keys, e):
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "block" and "no_block" in keys:
        e.answer([keys.index("no_block")])
    elif d["kind"] == "choose_breaker":
        e.answer([max(range(len(keys)),
                      key=lambda i: int(keys[i].split(":")[1]))])
    elif d["kind"] == "choose_shields":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def test_pilot688_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot688_cards_destroyed_then_summon_from_graveyard():
    """実カード: バトル敗北で破壊され、may に yes で山札の一番下へ行き、
    墓地の死神盗掘男（dmc60-009）がバトルゾーンに出る。死神信徒は墓地に残る。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm39-028"],
               "graveyard": ["dmc60-009", "dm24bd4-009"],
               "shield": ["T001"] * 5},
              {"bz": ["T010"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"opp_attacked": False, "attacked": False}

    def plan(d, keys):
        if d["kind"] == "attack" and d.get("player") == 1 \
                and not state["opp_attacked"] \
                and "attack:T010:player" in keys:
            e.answer([keys.index("attack:T010:player")])
            state["opp_attacked"] = True
            return
        if d["kind"] == "attack" and d.get("player") == 0 \
                and state["opp_attacked"] and not state["attacked"] \
                and "attack:dm39-028:T010" in keys:
            e.answer([keys.index("attack:dm39-028:T010")])
            state["attacked"] = True
            return
        if d["kind"] == "yes_no" and d.get("player") == 0:
            e.answer([keys.index("yes")])
            return
        if d["kind"] == "choose_cards" and d.get("player") == 0:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "dmc60-009"]
            assert idx, keys
            e.answer(idx)
            return
        _generic(d, keys, e)

    _drive(e, plan, lambda e: "dmc60-009" in _defns(e, "bz", 0))
    assert "dmc60-009" in _defns(e, "bz", 0)
    assert "dm24bd4-009" in _defns(e, "graveyard", 0)
    assert "dm39-028" not in _defns(e, "graveyard", 0)
    assert _defns(e, "deck", 0)[-1] == "dm39-028"
