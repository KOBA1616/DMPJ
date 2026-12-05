# -*- coding: utf-8 -*-
"""第676弾: trigger_when_chosen — 「相手がこのクリーチャーを選んだ時」。

形: 新語彙なし。確立形の組み合わせのみ。革命チェンジ（declare は partial の
構築済み形そのまま）＋バトル中パワー+4000（static battle_power）＋「相手が
このクリーチャーを選んだ時」追加ターン（trigger when {event: choose, subject: self}
→ op extra_turn）。先行形は dmsp02-010《熱血星龍 ガイギンガ GS》（static
battle_power 4000＋trigger choose → extra_turn）。choose イベントは相手が
choose_cards で自分の bz クリーチャーを選んだ時に収集される
（selectors.py の _choose_cards）。

テスト上の注意:
- 踏み台は T1611（火・コスト1の呪文。クリーチャー1体を選びタップする）。
  破壊しないので選ばれたクリーチャーは場に残り、誘発が素直に解決する。
- 追加ターンの観測は第263弾の形: ターン3開始時に active == 0 かつ
  extra_turn is True（選ばなかった対照では extra_turn is False）。
- バトル中+4000の判別には T1613（パワー10000）を使う。+4000 が無ければ
  9000 < 10000 で負ける。
- 攻撃対象はタップしたクリーチャーだけなので、守備側は setup 直後に直接
  tapped = True にする（第122弾の形）。
- declare 決定は kind "declare_<window>"、選択肢 key は "declare:<defn>:<ab>"
  で min 0（辞退可）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1610 = {
    "id": "T1610", "name": "シン・ガイギンガ型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 7, "power": 9000, "mana": 1,
    "races": ["ガイアール・コマンド・ドラゴン", "ハムカツ団"],
    "text": ("革命チェンジ：火のドラゴン\nW・ブレイカー\n"
             "バトル中、このクリーチャーのパワーを+4000する。\n"
             "相手がこのクリーチャーを選んだ時、このターンの後に自分のターンを追加する。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"civs": ["fire"], "race_has": "ドラゴン"}}},
         "effect": [{"op": "swap", "out": {"ref": "event.subject"},
                     "in": {"ref": "self"}}]},
        {"kind": "static", "affects": "self",
         "mod": {"battle_power": {"amount": 4000}}},
        {"kind": "trigger",
         "when": {"event": "choose", "subject": "self"},
         "effect": [{"op": "extra_turn"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, p))


def _drive(e, stop, choose=None, play=None, attack_with=None, attack_key=None,
           declare_key=None, limit=800):
    """汎用ドライバ（第263弾の形）。choose/play/attack/declare はフック。"""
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
        if kind == "attack" and attack_with is not None:
            prefix = attack_key or f"attack:{attack_with}:"
            hit = next((i for i, k in enumerate(keys) if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
                if stop(e):
                    return
                continue
        if kind.startswith("declare") and declare_key is not None:
            if declare_key in keys:
                e.answer([keys.index(declare_key)])
            else:
                e.answer([])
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


def test_pilot676_parse():
    assert parse_card(FORM_T1610, TABLES) is not None
    t = parse_card(FORM_T1610, TABLES)
    # double_breaker は static {breaks: 2} に展開され先頭に追加される（第690弾）。
    assert [a["kind"] for a in t.abilities] == ["static", "declare", "static", "trigger"]
    assert t.abilities[0]["mod"] == {"breaks": 2}
    assert t.abilities[2]["mod"]["battle_power"]["amount"] == 4000
    assert t.abilities[3]["when"] == {"event": "choose", "subject": "self"}


def test_pilot676_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1610))
    assert errs == [], [e.message for e in errs]


def test_pilot676_invalid():
    # trigger の once は bool のみ。
    bad = copy.deepcopy(FORM_T1610)
    bad["abilities"][2]["once"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot676_choose_grants_extra_turn(rules):
    """相手が T1610 を選ぶと、相手ターンの直後に自分の追加ターンが来る。"""
    e = setup(rules, {"bz": ["T1610"]},
              {"hand": ["T1611"], "mana": ["T1610"]})
    _drive(e, lambda e: e.s.turn == 3,
           choose=_choose_defn("T1610"),
           play=_play_once("play:T1611", 2))
    assert e.s.active == 0 and e.s.extra_turn is True


def test_pilot676_choose_other_no_extra_turn(rules):
    """相手が別のクリーチャーを選んでも追加ターンは付かない。"""
    e = setup(rules, {"bz": ["T1610", "T001"]},
              {"hand": ["T1611"], "mana": ["T1610"]})
    _drive(e, lambda e: e.s.turn == 3,
           choose=_choose_defn("T001"),
           play=_play_once("play:T1611", 2))
    assert e.s.active == 0 and e.s.extra_turn is False


def test_pilot676_battle_power(rules):
    """バトル中+4000: 9000 では勝てないパワー10000に勝つ。"""
    e = setup(rules, {"bz": ["T1610"]}, {"bz": ["T1613"]})
    defender = next(c for c in e.zlist("bz", 1)
                    if e.s.cards[c].defn == "T1613")
    e.s.cards[defender].tapped = True
    _drive(e, lambda e: _in_zone(e, "graveyard", 1, "T1613"),
           attack_with="T1610", attack_key="attack:T1610:T1613")
    assert _in_zone(e, "graveyard", 1, "T1613")
    assert _in_zone(e, "bz", 0, "T1610")


def test_pilot676_declare_swap(rules):
    """火のドラゴンが攻撃する時、手札の T1610 と入れ替わる（革命チェンジ）。"""
    e = setup(rules, {"bz": ["T1612"], "hand": ["T1610"]}, {})
    _drive(e, lambda e: _in_zone(e, "bz", 0, "T1610"),
           attack_with="T1612", attack_key="attack:T1612:player",
           declare_key="declare:T1610:1")  # declare は展開後の添字1（先頭に breaks static）
    assert _in_zone(e, "bz", 0, "T1610")
    assert _in_zone(e, "hand", 0, "T1612")
