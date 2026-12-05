# -*- coding: utf-8 -*-
"""第689弾の実カード側: dmpcd03-b04《憎悪と怒りの獄門》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（条件成立
時に唱えて相手のシールドを split する）。実挙動テストは submit に
よる登録後に通る（full_rules は converted.yaml から読むため）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dmpcd03-b04", "name": "憎悪と怒りの獄門",
    "types": ["spell"], "civs": ["darkness", "fire"],
    "cost": 6, "mana": 1,
    "cast_if": {
        "cmp": [
            {"count": {"zone": "shield", "owner": "opp"}},
            ">",
            {"count": {"zone": "shield", "owner": "you"}},
        ],
    },
    "spell": [
        {"op": "choose",
         "select": {"zone": "shield", "owner": "opp",
                    "chooser": "opponent",
                    "count": {"count": {"zone": "shield", "owner": "you"}}},
         "as": "kept"},
        {"op": "move",
         "select": {"zone": "shield", "owner": "opp",
                    "exclude": {"ref": "kept"}, "count": "all"},
         "to": "hand", "reason": "return"},
    ],
    # partial に rule 処理済みの内容が無いため merge_split は走らず、
    # 提出した text がそのまま登録される（第690弾の訂正記録を参照）。
    "text": ("相手のシールドが自分のより多ければ、この呪文を唱えることができる。\n"
             "自分のシールドと同じ数のシールドを、相手は自身のシールドゾーンから選ぶ。"
             "相手は残りのシールドを手札に加える。(相手は、こうして手札に加えたシールドカードの「S・トリガー」を使える)"),
    "source": {"official": "dmpcd03-b04", "review": "pending",
               "aliases": ["dm11-s04", "dmc58-009"]},
}


def _drive(e, plan, stop, limit=1200):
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


def test_pilot689_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot689_cards_gate_open_and_shields_split():
    """実カード: 条件成立（相手シールド5＞自分2）で唱え、相手が2枚を
    選び残り3枚が相手の手札へ（＋ターン開始ドロー1枚）。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmpcd03-b04"], "shield": ["T001"] * 2,
               "mana": ["T1444", "T1534", "T001", "T001", "T001", "T001"]},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"cast": False}

    def plan(d, keys):
        if d["kind"] == "main" and d.get("player") == 0 \
                and not state["cast"]:
            assert "play:dmpcd03-b04" in keys
            e.answer([keys.index("play:dmpcd03-b04")])
            state["cast"] = True
            return
        _generic(d, keys, e)

    def stop(e):
        return len(e.zlist("shield", 1)) == 2 \
            and len(e.zlist("graveyard", 0)) == 1

    _drive(e, plan, stop)
    assert state["cast"] is True
    assert len(e.zlist("shield", 0)) == 2
    assert len(e.zlist("hand", 1)) == 4
    assert len(e.zlist("shield", 1)) == 2
    assert len(e.zlist("graveyard", 0)) == 1
