# -*- coding: utf-8 -*-
"""第671弾の実カードテスト: dm26ex2-mc021《“必駆”蛮触礼亞》（bads）。

実カードでプロト T1603 と同じ挙動（B・A・D・S の軽減＋捨て札、
ビートジョッキーを出してバトルさせ、ターンの終わりに破壊）になることを
確かめる。同名別刷りは dmbd19-008 / dmex02-061 / dmex17-065 /
dmrp03-024 / promoy17-086 / promoy18-055（by_product で同名を確認済み）で、
source.aliases として畳み込まれている。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_021 = {
    "id": "dm26ex2-mc021", "name": "“必駆”蛮触礼亞",
    "types": ["spell"], "civs": ["fire"],
    "cost": 5, "mana": 1,
    "text": ("B・A・D・S 2（この呪文を唱えるコストを２少なくしてもよい。そうしたら、自分の手札を１枚捨てる）\n"
             "ビートジョッキー・クリーチャーを１体、自分の手札から出してもよい。そうしたら、相手のクリーチャーを１体選ぶ。その２体をバトルさせる。そのターンの終わりに、そのビートジョッキーを破壊する。"),
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"opt_reduce": {"amount": 2,
                                "do": {"select": {"zone": "hand",
                                                  "owner": "you"},
                                       "min": 1, "max": 1,
                                       "move_to": "graveyard"}}}},
    ],
    "spell": [
        {"op": "may",
         "body": [
             {"op": "play_free",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "race_has": "ビートジョッキー"},
                         "count": 1},
              "as": "bj"},
             {"op": "force_battle",
              "a": {"ref": "bj"},
              "b": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]},
                    "count": 1}},
             {"op": "delayed_trigger",
              "when": {"event": "turn_end"},
              "effect": [{"op": "destroy", "select": {"ref": "bj"}}]},
         ]},
    ],
}

SPELL = "dm26ex2-mc021"
BEAT = "T1604"  # 踏み台のビートジョッキー（火・コスト3・パワー3000）
DUMMY = "T001"  # 非ビートジョッキーの踏み台（種族 テスト・捨て札役）
FIRE3 = ["dm01-097", "dm01-098", "dm11-050"]
FIRE5 = FIRE3 + ["dm16-050", "dm18-124"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    if mode == "reduce":
        p0 = {"hand": [SPELL, DUMMY, BEAT], "mana": list(FIRE3),
              "bz": [], "deck": [DUMMY], "shield": [DUMMY] * 5}
    elif mode == "normal":
        p0 = {"hand": [SPELL, BEAT], "mana": list(FIRE5),
              "bz": [], "deck": [DUMMY], "shield": [DUMMY] * 5}
    else:  # no_bj
        p0 = {"hand": [SPELL], "mana": list(FIRE5),
              "bz": [], "deck": [DUMMY], "shield": [DUMMY] * 5}
    p1 = {"bz": [DUMMY], "mana": [DUMMY] * 5, "deck": [DUMMY],
          "shield": [DUMMY] * 5}
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    st = {"cast": False, "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1 and e.s.turn == 2:
            assert st["cast"], "dm26ex2-mc021 を唱えていない"
            if mode == "reduce":
                assert sorted(_defns(e, "graveyard", 0)) == \
                    sorted([DUMMY, SPELL, BEAT]), _defns(e, "graveyard", 0)
                assert sorted(_defns(e, "graveyard", 1)) == [DUMMY], \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                mana = e.zlist("mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 3
            elif mode == "normal":
                assert sorted(_defns(e, "graveyard", 0)) == \
                    sorted([SPELL, BEAT]), _defns(e, "graveyard", 0)
                assert sorted(_defns(e, "graveyard", 1)) == [DUMMY], \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                mana = e.zlist("mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 5
            else:  # no_bj
                assert sorted(_defns(e, "graveyard", 0)) == [SPELL], \
                    _defns(e, "graveyard", 0)
                assert _defns(e, "graveyard", 1) == [], \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [DUMMY], _bz_defns(e, 1)
                mana = e.zlist("mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 5
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if not st["cast"] and f"play:{SPELL}" in keys:
                e.answer([keys.index(f"play:{SPELL}")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_cards":
            if keys == ["reduce", "normal"]:
                e.answer([0] if mode == "reduce" else [1])
            elif any("T001" in k for k in keys):
                e.answer([[i for i, k in enumerate(keys)
                           if "T001" in k][0]])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([0] if mode != "no_bj" else [1])
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d["min"])))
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


def test_pilot671_cards_parse():
    assert parse_card(FORM_021, TABLES) is not None


def test_pilot671_cards_bads_reduce_and_discard(rules):
    st = _run(rules, "reduce")
    assert st["cast"] and st["checked"]


def test_pilot671_cards_bads_normal_cost(rules):
    st = _run(rules, "normal")
    assert st["cast"] and st["checked"]


def test_pilot671_cards_bads_no_beat_jockey(rules):
    st = _run(rules, "no_bj")
    assert st["cast"] and st["checked"]
