"""語彙パイロット第558弾の実カード parse テスト（ラウンド592で登録）。

discard_equal_to_drawn_count 家族:
- dm24-021 外道神カイカイ: リンクしていて自分がカードを引いた時、
  引いた枚数と同じ数の手札を相手は選んで捨てる（when {event: draw}
  誘発＋link_count>=2 の if＋chooser: opp の discard）。
実挙動は proto のリンク相手（T1469）とドロー呪文役（T1470）で固定する。
"""
import os
from collections import Counter
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_021 = {
    "id": "dm24-021", "name": "外道神カイカイ",
    "types": ["creature"], "civs": ["darkness"], "cost": 5,
    "power": 4000, "races": ["ゴッド"],
    "mana": 1, "keywords": ["right_g_link"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast", "player": "opp"},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
        {"kind": "trigger",
         "when": {"event": "draw", "player": "you"},
         "if": {"cmp": [{"link_count": "self"}, ">=", 2]},
         "effect": [{"op": "discard",
                     "select": {"zone": "hand", "owner": "opp",
                                "chooser": "opp", "count": 1}}]},
    ],
    "text": ("相手が呪文を唱えた時、カードを１枚引いてもよい。\n"
             "G・リンク《邪道神キキ》の右横(バトルゾーンに自分の指定ゴッドが"
             "あれば、このカードをリンクしてもよい。リンクしたゴッドは、"
             "各ゴッドの特性(パワーや能力)を持つ１体のクリーチャーとなる。"
             "バトルゾーンを離れる時は、どちらか１枚を選ぶ)\n"
             "このクリーチャーがリンクしていて、自分がカードを引いた時、"
             "引いた枚数と同じ数の手札を相手は選んで捨てる。"),
}


def test_021_parse_and_skeleton():
    d = find(CONV, "dm24-021")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_021
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def test_021_linked_draw_makes_opponent_discard():
    """実カード: キキ型とリンクして2枚引くと、相手は2枚選んで捨てる。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T1469"],
               "hand": ["dm24-021", "T1470"],
               "mana": ["dm24-021", "T001", "T001", "T001", "T001",
                        "dm24-021", "T001"],
               "shield": ["T001"] * 5},
        "p1": {"hand": ["T001"] * 4, "shield": ["T001"] * 5},
        "seed": 592})
    played = False
    cast = False
    discards = 0
    payments = 0
    for _ in range(300):
        if cast and _defns(e, "graveyard", 1)["T001"] >= 2:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_unlink":
            e.answer([keys.index("done")])
        elif d["kind"] == "choose_link_target":
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("bz:T1469"))])
        elif d["kind"] == "pay_mana":
            payments += 1
            if payments == 1:
                idx = next(i for i, k in enumerate(keys)
                           if k.count("dm24-021") == 1)
            else:
                idx = next(i for i, k in enumerate(keys)
                           if "dm24-021" in k)
            e.answer([idx])
        elif d["kind"] == "main" and not played and "play:dm24-021" in keys:
            e.answer([keys.index("play:dm24-021")])
            played = True
        elif d["kind"] == "main" and played and not cast \
                and "play:T1470" in keys:
            e.answer([keys.index("play:T1470")])
            cast = True
        elif d["kind"] == "choose_cards" and d["player"] == 1:
            discards += 1
            e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d["min"])))
    assert played and cast
    kai = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "dm24-021")
    assert e.s.cards[kai].link != 0
    assert discards == 2
    assert len(e.zlist("hand", 0)) == 2
    assert _defns(e, "graveyard", 0)["T1470"] == 1
    assert len(e.zlist("hand", 1)) == 2
    assert _defns(e, "graveyard", 1)["T001"] == 2
