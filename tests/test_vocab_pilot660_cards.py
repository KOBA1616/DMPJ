# -*- coding: utf-8 -*-
"""第660弾の実カードテスト: dmrp07-s04《卍堕呪 ゾグジグス》（under_count）。

実カードでプロト T1589 と同じ挙動（下の枚数分のドロー・バウンス、
このターンの詠唱禁止）になることを確かめる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()


@pytest.fixture(scope="module")
def rules():
    return full_rules()

FORM_017 = {
    "id": "dmrp07-s04", "name": "卍堕呪 ゾグジグス",
    "types": ["spell"], "civs": ["water"],
    "cost": 6, "mana": 1, "races": ["魔導具"],
    "text": ("自分のクリーチャーを１体選ぶ。そのクリーチャーに含まれるカード１枚につき、"
             "カードを１枚引いてもよい。その後、そのクリーチャーに含まれるカード１枚につき、"
             "相手のクリーチャーを１体選び、持ち主の手札に戻す。\n"
             "このターン、自分の手札の枚数以下のコストを持つ呪文を、相手は唱えられない。"),
    "spell": [
        {"op": "choose", "as": "target",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "may",
         "body": [{"op": "draw",
                   "count": {"count": {"under_of": {"ref": "target"}}}}]},
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]},
                    "count": {"count": {"under_of": {"ref": "target"}}}}},
        {"op": "modify",
         "select": {"zone": "hand", "owner": "opp",
                    "filter": {"types": ["spell"],
                               "cost_le": {"count": {"zone": "hand", "owner": "you"}}},
                    "count": "all"},
         "mod": {"deny": ["cast"]},
         "duration": "end_of_turn"},
    ],
}

SPELL = "dmrp07-s04"


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _bz_tops_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _run(rules, target):
    e = setup(rules,
              {"bz": ["T532", "T001"], "hand": ["T1587", SPELL],
               "mana": ["T1065"] * 2 + ["T012"] * 6, "shield": ["T001"] * 5},
              {"bz": ["T001", "T001"], "hand": ["T012", "T003"],
               "mana": ["T012"] * 6, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"evolved": False, "cast": False, "targeted": False,
          "bounced": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if not st["evolved"] and "play:T1587" in keys:
                e.answer([keys.index("play:T1587")])
                st["evolved"] = True
            elif not st["cast"] and f"play:{SPELL}" in keys:
                e.answer([keys.index(f"play:{SPELL}")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 1:
            assert st["cast"], "呪文が唱えられていない"
            assert "play:T012" in keys, f"T012 が唱えられない: {keys}"
            assert "play:T003" in keys, f"T003 が唱えられない: {keys}"
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
            return st
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            if not st["targeted"]:
                hit = [i for i, k in enumerate(keys) if target in k]
                assert hit, f"対象 {target} が選択肢に無い: {keys}"
                e.answer([hit[0]])
                st["targeted"] = True
            elif not st["bounced"]:
                assert target == "T1587", "下0枚のはずがバウンス選択が出た"
                e.answer([0])
                st["bounced"] = True
            else:
                e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and st["cast"]:
                def _cid(defn):
                    return next(c for c in e.zlist("hand", 1)
                                if e.s.cards[c].defn == defn)
                if target == "T1587":
                    assert _defns(e, "hand", 0) == ["T001"], _defns(e, "hand", 0)
                    assert _defns(e, "hand", 1).count("T001") == 1, _defns(e, "hand", 1)
                    assert _bz_tops_defns(e, 1) == ["T001"], _bz_tops_defns(e, 1)
                    assert not e.permits(_cid("T012"), "cast"), "T012（コスト1）が唱えられてしまう"
                    assert e.permits(_cid("T003"), "cast"), "T003（コスト2）が唱えられない"
                else:
                    assert _defns(e, "hand", 0) == [], _defns(e, "hand", 0)
                    assert _defns(e, "hand", 1) == ["T012", "T003"], _defns(e, "hand", 1)
                    assert _bz_tops_defns(e, 1) == ["T001", "T001"], _bz_tops_defns(e, 1)
                    assert e.permits(_cid("T012"), "cast"), "T012 が唱えられない"
                    assert e.permits(_cid("T003"), "cast"), "T003 が唱えられない"
            if "pass" in keys:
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
    raise AssertionError("相手ターン2の照合に到達しなかった")


def test_pilot660_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dmrp07-s04")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_017
    parse_card(d, TABLES)


def test_pilot660_cards_under_one(rules):
    st = _run(rules, target="T1587")
    assert st["evolved"] and st["cast"] and st["targeted"] and st["bounced"]


def test_pilot660_cards_under_zero(rules):
    st = _run(rules, target="T001")
    assert st["evolved"] and st["cast"] and st["targeted"] and not st["bounced"]
