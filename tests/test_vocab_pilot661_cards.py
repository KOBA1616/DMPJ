# -*- coding: utf-8 -*-
"""第661弾の実カードテスト: dm05-007《神魂の守護者シュノーク・ラー》
（replace_only_when_caused_by_opponent）。

実カードでプロト T1590 と同じ挙動（相手の効果によるマナ→墓地の移動だけを
任意置換でとどめる）になることを確かめる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_017 = {
    "id": "dm05-007", "name": "神魂の守護者シュノーク・ラー",
    "types": ["creature"], "civs": ["light"],
    "cost": 3, "power": 3000, "races": ["ガーディアン"], "mana": 1,
    "keywords": ["blocker", "cannot_attack_player"],
    "text": ("ブロッカー(相手クリーチャーが攻撃するとき、このクリーチャーをタップして、"
             "その攻撃を阻止してよい。そのあと、その相手クリーチャーとバトルする)\n"
             "このクリーチャーは、相手プレイヤーを攻撃できない。\n"
             "このクリーチャーがバトルゾーンにある間、相手によって自分のマナゾーンのカードが"
             "自分の墓地に置かれるとき、そのカードを自分のマナゾーンに戻してもよい。"),
    "abilities": [
        {"kind": "replace", "optional": True,
         "when": {"event": "move", "from": "mana", "to": "graveyard",
                  "subject": {"owner": "you"}, "by": "opp"},
         "instead": []},
    ],
}

GUARDIAN = "dm05-007"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    e = setup(rules,
              {"bz": [GUARDIAN], "hand": ["T1591"] if mode == "own" else [],
               "mana": ["T012", "T003", "T1215"], "shield": ["T001"] * 5},
              {"bz": ["T001"], "hand": ["T1215"],
               "mana": ["T1215"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"cast_own": False, "cast_opp": False, "replaced": None,
          "saw_replacement": False, "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if mode == "own" and d["player"] == 1 and st["cast_own"] and not st["checked"]:
                assert not st["saw_replacement"], "自分の効果で置換の諮問が出た"
                assert "T012" not in _defns(e, "mana", 0), _defns(e, "mana", 0)
                assert "T012" in _defns(e, "graveyard", 0), _defns(e, "graveyard", 0)
                st["checked"] = True
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if mode == "own" and not st["cast_own"] and "play:T1591" in keys:
                e.answer([keys.index("play:T1591")])
                st["cast_own"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 1:
            if mode != "own" and not st["cast_opp"] and "play:T1215" in keys:
                e.answer([keys.index("play:T1215")])
                st["cast_opp"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            hit = [i for i, k in enumerate(keys) if "T012" in k]
            assert hit, f"T012 が選択肢に無い: {keys}"
            e.answer([hit[0]])
        elif kind == "choose_replacement":
            st["saw_replacement"] = True
            assert d["player"] == 0, "置換の諮問が相手に回っている"
            rep = [i for i, k in enumerate(keys) if k.startswith("replace:")]
            assert rep, f"置換の選択肢が無い: {keys}"
            if mode == "accept":
                e.answer([rep[0]])
                st["replaced"] = True
            else:
                assert "decline" in keys, f"decline が無い: {keys}"
                e.answer([keys.index("decline")])
                st["replaced"] = False
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if mode != "own" and st["cast_opp"] and not st["checked"]:
                assert st["saw_replacement"], "相手の効果で置換の諮問が出なかった"
                if mode == "accept":
                    assert "T012" in _defns(e, "mana", 0), _defns(e, "mana", 0)
                    assert "T012" not in _defns(e, "graveyard", 0), _defns(e, "graveyard", 0)
                else:
                    assert "T012" not in _defns(e, "mana", 0), _defns(e, "mana", 0)
                    assert "T012" in _defns(e, "graveyard", 0), _defns(e, "graveyard", 0)
                st["checked"] = True
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot661_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dm05-007")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_017
    parse_card(d, TABLES)


def test_pilot661_cards_opponent_mana_burn_is_replaced(rules):
    st = _run(rules, mode="accept")
    assert st["cast_opp"] and st["replaced"] is True


def test_pilot661_cards_declining_lets_it_go_to_graveyard(rules):
    st = _run(rules, mode="decline")
    assert st["cast_opp"] and st["replaced"] is False


def test_pilot661_cards_own_effect_does_not_trigger_replacement(rules):
    st = _run(rules, mode="own")
    assert st["cast_own"] and not st["saw_replacement"]
