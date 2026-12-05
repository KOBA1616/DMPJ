# -*- coding: utf-8 -*-
"""第676弾の実カード側: dm25ex2-cho019《シン・ガイギンガ》。

登録形 == 提出形の照合（FORM_019）と、実カードでの実挙動（choose 追加ターン／
バトル中+4000／革命チェンジ入れ替え）。踏み台は proto の T1611/T1612/T1613
を流用する。declare の添字は展開後の1（先頭に double_breaker の breaks static）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_019 = {
    "id": "dm25ex2-cho019", "name": "シン・ガイギンガ",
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
    "source": {"official": "dm25ex2-cho019", "review": "pending",
               "aliases": ["dmex12-006", "promoy15-066"]},
}


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, p))


def _drive(e, stop, choose=None, play=None, attack_with=None, attack_key=None,
           declare_key=None, limit=800):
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


def test_pilot676_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_019, load_tables()) is not None


def test_pilot676_cards_choose_grants_extra_turn():
    rules = full_rules()
    e = setup(rules, {"bz": ["dm25ex2-cho019"]},
              {"hand": ["T1611"], "mana": ["dm25ex2-cho019"]})
    _drive(e, lambda e: e.s.turn == 3,
           choose=_choose_defn("dm25ex2-cho019"),
           play=_play_once("play:T1611", 2))
    assert e.s.active == 0 and e.s.extra_turn is True


def test_pilot676_cards_battle_power():
    rules = full_rules()
    e = setup(rules, {"bz": ["dm25ex2-cho019"]}, {"bz": ["T1613"]})
    defender = next(c for c in e.zlist("bz", 1)
                    if e.s.cards[c].defn == "T1613")
    e.s.cards[defender].tapped = True
    _drive(e, lambda e: _in_zone(e, "graveyard", 1, "T1613"),
           attack_with="dm25ex2-cho019",
           attack_key="attack:dm25ex2-cho019:T1613")
    assert _in_zone(e, "graveyard", 1, "T1613")
    assert _in_zone(e, "bz", 0, "dm25ex2-cho019")


def test_pilot676_cards_declare_swap():
    rules = full_rules()
    e = setup(rules, {"bz": ["T1612"], "hand": ["dm25ex2-cho019"]}, {})
    _drive(e, lambda e: _in_zone(e, "bz", 0, "dm25ex2-cho019"),
           attack_with="T1612", attack_key="attack:T1612:player",
           declare_key="declare:dm25ex2-cho019:1")
    assert _in_zone(e, "bz", 0, "dm25ex2-cho019")
    assert _in_zone(e, "hand", 0, "T1612")
