# -*- coding: utf-8 -*-
"""第678弾: break_replacement_shield_charge — ブレイクのかわりにシールド化
（自分のクリーチャーがシールドをブレイクする時、かわりに山札の上から1枚目を
シールド化する）＋離脱時のシールド化。

形: 新語彙なし。確立形の組み合わせのみ。
- ブレイク置換は kind: replace＋when {event: break, subject: self}＋instead
  [move {from_top: 1} → shield reason: charge]（dmsp02-002 の確立形）。
  ブレイクの諮問はシールド1枚ずつ行われる（events.py _break_consult）ため、
  W・ブレイカーの2枚分とも置換され、山札の上2枚がシールド化される。
  置換されたシールドは「ブレイクされた」ことにならない。
- 離脱誘発は when {event: move, from: bz, subject: self}（第551弾）。
- シールド化は move {select: {zone: deck, owner: you, from_top: 1},
  to: shield, reason: charge}（dm22ex2-068 の確立形）。
- いずれも原文に「してもよい」が無いため may なし（必須）。

テスト上の注意:
- ブレイク置換のテスト: 自分のシールドが増える（被害者のシールドは残る）。
  W・ブレイカーで2枚ブレイク → 自分のシールド 5 → 7、山札 -2、相手の手札は
  ターン2開始のドロー1枚のみ。
- 離脱の踏み台は T710（相手の破壊呪文）。相手ターンに唱えさせる。
- 対照: 他のクリーチャーがブレイクする時は置換されない（通常ブレイク）。
- 停止点がターンを跨ぐと、次のターンの開始ドローが手札・山札の数に混ざる
  （離脱テストの山札 -2 はシールド化1＋ターン3ドロー1、対照テストの手札2枚は
  ブレイク1＋ターン3ドロー1）。期待値はそれを見込むこと（第660弾の留保）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1618 = {
    "id": "T1618", "name": "回帰の守護者タテフ・エール型",
    "types": ["creature"], "civs": ["light"],
    "cost": 3, "power": 6500, "mana": 1,
    "races": ["ガーディアン"],
    "text": ("W・ブレイカー\n"
             "このクリーチャーがシールドをブレイクする時、かわりに自分の山札の上から１枚目をシールド化する。\n"
             "このクリーチャーが離れた時、自分の山札の上から１枚目をシールド化する。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "break", "subject": "self"},
         "instead": [{"op": "move",
                      "select": {"zone": "deck", "owner": "you", "from_top": 1},
                      "to": "shield", "reason": "charge"}]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "deck", "owner": "you", "from_top": 1},
                     "to": "shield", "reason": "charge"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _drive(e, stop, choose=None, play=None, attack_with=None, attack_key=None,
           attacker=0, limit=800):
    """汎用ドライバ（第263弾の形）。"""
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_cards" and choose is not None:
            ans = choose(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "main" and play is not None:
            ans = play(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "attack" and attack_with is not None and e.s.active == attacker:
            prefix = attack_key or f"attack:{attack_with}:"
            hit = next((i for i, k in enumerate(keys) if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def _choose_defn(defn):
    def choose(e, d):
        idx = [i for i, o in enumerate(d["options"])
               if e.s.cards[o["cid"]].defn == defn]
        assert idx, f"{defn} が選択肢に無い"
        return idx[:1]
    return choose


def _play_once(key, turn):
    played = {"n": 0}

    def play(e, d):
        keys = [o["key"] for o in d["options"]]
        if key in keys and played["n"] == 0 and e.s.turn == turn:
            played["n"] += 1
            return [keys.index(key)]
        return None
    return play


def test_pilot678_parse():
    assert parse_card(FORM_T1618, TABLES) is not None
    t = parse_card(FORM_T1618, TABLES)
    # double_breaker は static {breaks: 2} に展開され先頭に追加される（第690弾）。
    assert [a["kind"] for a in t.abilities] == ["static", "replace", "trigger"]
    assert t.abilities[0]["mod"] == {"breaks": 2}
    assert t.abilities[1]["when"] == {"event": "break", "subject": "self"}
    assert t.abilities[2]["when"] == {"event": "move", "from": "bz",
                                       "subject": "self"}


def test_pilot678_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1618))
    assert errs == [], [e.message for e in errs]


def test_pilot678_invalid():
    # trigger の once は bool のみ。
    bad = copy.deepcopy(FORM_T1618)
    bad["abilities"][1]["once"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot678_break_replaced_by_shield_charge(rules):
    """W・ブレイカーの2枚とも置換され、自分のシールドが2枚増える。"""
    e = setup(rules, {"bz": ["T1618"]}, {})
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: len(e.zlist("shield", 0)) == 7,
           attack_with="T1618", attack_key="attack:T1618:player")
    assert len(e.zlist("shield", 0)) == 7
    assert len(e.zlist("shield", 1)) == 5  # 被害者のシールドは残る
    assert len(e.zlist("deck", 0)) == deck_before - 2
    # 相手の手札はターン2開始のドロー1枚のみ。ブレイクされたシールドは無い。
    assert len(e.zlist("hand", 1)) == 1


def test_pilot678_leave_shield_charges(rules):
    """破壊されて離れると、山札の上1枚がシールド化される。"""
    e = setup(rules, {"bz": ["T1618"]},
              {"hand": ["T710"], "mana": ["T710"]})
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: len(e.zlist("shield", 0)) == 6,
           choose=_choose_defn("T1618"),
           play=_play_once("play:T710", 2))
    assert len(e.zlist("shield", 0)) == 6
    # 山札 -2 はシールド化1枚＋ターン3開始のドロー1枚。
    assert len(e.zlist("deck", 0)) == deck_before - 2
    assert any(e.s.cards[c].defn == "T1618"
               for c in e.zlist("graveyard", 0))


def test_pilot678_other_creature_break_not_replaced(rules):
    """他のクリーチャーのブレイクは置換されず、通常どおり手札へ行く。"""
    e = setup(rules, {"bz": ["T1618"]}, {"bz": ["T001"]})
    defender = next(c for c in e.zlist("bz", 1)
                    if e.s.cards[c].defn == "T001")
    e.s.cards[defender].tapped = True
    deck_before = len(e.zlist("deck", 0))
    _drive(e, lambda e: len(e.zlist("shield", 0)) == 4,
           attack_with="T001", attack_key="attack:T001:player", attacker=1)
    assert len(e.zlist("shield", 0)) == 4
    # 手札 2枚はブレイクされたシールド1枚＋ターン3開始のドロー1枚。
    assert len(e.zlist("hand", 0)) == 2
    # 山札 -1 はターン3開始のドローのみ。シールド化は起きていない。
    assert len(e.zlist("deck", 0)) == deck_before - 1
