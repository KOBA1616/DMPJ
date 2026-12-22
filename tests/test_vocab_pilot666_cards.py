# -*- coding: utf-8 -*-
"""第666弾の実カードテスト: dm22ex1-031《"麗片禅"戦車 バッドラマー》（bad_filter）。

実カードでプロト T1596 と同じ挙動（バトル勝利で1枚引き、「B・A・D」を持つ
ビートジョッキーだけを手札から出し、ターンの終わりに破壊する）になることを
確かめる。同名別刷りは無い（by_product に dm22ex1-031 のみ）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_031 = {
    "id": "dm22ex1-031", "name": '"麗片禅"戦車 バッドラマー',
    "types": ["creature"], "civs": ["fire"],
    "cost": 8, "power": 8000, "races": ["ビートジョッキー"], "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "text": ("B・A・D ２（このクリーチャーの召喚コストを２少なくしてもよい。そうしたら、"
             "このターンの終わりにこのクリーチャーを破壊する）\n"
             "スピードアタッカー　W・ブレイカー\n"
             "このクリーチャーが出た時、相手のクリーチャーを１体選んでもよい。その選んだ"
             "クリーチャーとこのクリーチャーをバトルさせる。\n"
             "このクリーチャーがバトルに勝った時、カードを１枚引く。その後、「B・A・D」を"
             "持つビートジョッキーを１体、自分の手札から出してもよい。このターンの終わりに、"
             "そのビートジョッキーを破壊する。"),
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": 2, "then": "destroy"}}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "force_battle",
                   "a": {"ref": "self"},
                   "b": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1}},
              ]},
         ]},
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "effect": [
             {"op": "draw", "count": 1},
             {"op": "may",
              "body": [
                  {"op": "play_free",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "races": ["ビートジョッキー"],
                                         "pattern": "bad"},
                              "count": 1},
                   "as": "played"},
                  {"op": "delayed_trigger",
                   "when": {"event": "turn_end"},
                   "effect": [
                       {"op": "destroy", "select": {"ref": "played"}},
                   ]},
              ]},
         ]},
    ],
}

GUARDIAN = "dm22ex1-031"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, hand):
    """ターン1に dm22ex1-031 が T001 とバトルして勝つ。
    hand == [dm24bd1-013, dm24sd1-009, dmex04-043]: バトル勝利で1枚引き、
    may で B・A・D の dm24bd1-013／dmex04-043 だけが選択肢に出る。
    dm24bd1-013 を出すとターンの終わりに破壊される。
    hand == [dm24sd1-009]: B・A・D が無いので may に「はい」と答えても
    何も出ず、何も破壊されない。
    出た時の force_battle の may には「いいえ」と答える。
    照合点は相手ターン2開始の charge 決定。
    """
    e = setup(rules,
              {"hand": list(hand), "mana": ["T001"] * 5,
               "bz": [GUARDIAN], "deck": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"attacked": False, "saw_may": False, "picked": False,
          "checked": False, "tapped_late": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if not st["tapped_late"] and d.get("player") == 0:
            st["tapped_late"] = True
            e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
        if kind == "charge" and d.get("player") == 1:
            if hand == ["dm24bd1-013", "dm24sd1-009", "dmex04-043"]:
                assert st["saw_may"], "may が出ていない"
                assert st["picked"], "dm24bd1-013 を出していない"
                assert "dm24bd1-013" in _defns(e, "graveyard", 0), \
                    _defns(e, "graveyard", 0)
                assert "dm24bd1-013" not in _defns(e, "bz", 0), \
                    _defns(e, "bz", 0)
                assert "dm24sd1-009" in _defns(e, "hand", 0), \
                    _defns(e, "hand", 0)
                assert "dmex04-043" in _defns(e, "hand", 0), \
                    _defns(e, "hand", 0)
                assert GUARDIAN in _defns(e, "bz", 0), _defns(e, "bz", 0)
            else:
                assert st["saw_may"], "may が出ていない"
                assert not st["picked"], "B・A・D が無いのに何か出た"
                assert "dm24sd1-009" in _defns(e, "hand", 0), \
                    _defns(e, "hand", 0)
                assert _defns(e, "graveyard", 0) == [], \
                    _defns(e, "graveyard", 0)
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            # 攻撃前の may は出た時の force_battle（「いいえ」）。
            # 攻撃後の may がバトル勝利の出し入れ（「はい」）
            if not st["attacked"]:
                e.answer([keys.index("no")])
            else:
                assert not st["saw_may"], "may が2回出た"
                st["saw_may"] = True
                e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            defns = [e.s.cards[o["cid"]].defn for o in d["options"]]
            assert set(defns) == {"dm24bd1-013", "dmex04-043"}, \
                f"選択肢が B・A・D だけになっていない: {defns}"
            e.answer([defns.index("dm24bd1-013")])
            st["picked"] = True
        elif kind == "attack" and d["player"] == 0:
            if not st["attacked"] and f"attack:{GUARDIAN}:T001" in keys:
                e.answer([keys.index(f"attack:{GUARDIAN}:T001")])
                st["attacked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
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


def test_pilot666_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dm22ex1-031")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_031
    assert d["source"] == {"official": "dm22ex1-031", "review": "pending"}, \
        d["source"]
    parse_card(d, TABLES)


def test_pilot666_cards_play_bad_beat_jockey_then_destroy(rules):
    """実カードでも B・A・D のビートジョッキーだけが出て、ターンの終わりに破壊される。"""
    st = _run(rules, ["dm24bd1-013", "dm24sd1-009", "dmex04-043"])
    assert st["attacked"] and st["saw_may"] and st["picked"] and st["checked"]


def test_pilot666_cards_no_bad_in_hand_means_nothing_played(rules):
    """実カードでも手札に B・A・D が無ければ何も出ない。"""
    st = _run(rules, ["dm24sd1-009"])
    assert st["attacked"] and st["saw_may"] and not st["picked"] and st["checked"]
