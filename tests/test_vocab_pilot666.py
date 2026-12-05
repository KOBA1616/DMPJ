# -*- coding: utf-8 -*-
"""第666弾: dm22ex1-031《"麗片禅"戦車 バッドラマー》（bad_filter）。

火・コスト8・パワー8000のビートジョッキー:
「B・A・D ２（このクリーチャーの召喚コストを２少なくしてもよい。そうしたら、
このターンの終わりにこのクリーチャーを破壊する）
スピードアタッカー　W・ブレイカー
このクリーチャーが出た時、相手のクリーチャーを１体選んでもよい。その選んだ
クリーチャーとこのクリーチャーをバトルさせる。
このクリーチャーがバトルに勝った時、カードを１枚引く。その後、「B・A・D」を
持つビートジョッキーを１体、自分の手札から出してもよい。このターンの終わりに、
そのビートジョッキーを破壊する。」

要点（第666弾。新語彙 pattern: bad）:
- 「B・A・D を持つ」は pattern フィルタの新値 ``bad`` で表す
  （opt_reduce の then: destroy を持つ定義。J・O・E の ``joe``
  ＝ then: deck_bottom_draw と同型の定義判定。第528弾の pattern
  フィルタの拡張）。keyword_patterns.yaml の ``bad`` と同じ判定。
- 出したカードは play_free の ``as: played`` で束縛し、delayed_trigger
  {event: turn_end} で破壊する（ニンジャの「出してターンの終わりに
  山札の下へ」と同型。dm23ex1-057 の先例）。
- 候補が0枚の select は決定を出さず空で返るため、may に「はい」と答えても
  B・A・D が無ければ何も起きない。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1596 = {
    "id": "T1596", "name": "バッドラマー型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 8, "power": 8000, "races": ["ビートジョッキー"], "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "text": ("B・A・D ２（このクリーチャーの召喚コストを２少なくしてもよい。そうしたら、"
             "このターンの終わりにこのクリーチャーを破壊する）\n"
             "スピードアタッカー　W・ブレイカー\n"
             "このクリーチャーがバトルに勝った時、カードを１枚引く。その後、「B・A・D」を"
             "持つビートジョッキーを１体、自分の手札から出してもよい。このターンの終わりに、"
             "そのビートジョッキーを破壊する。"),
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": 2, "then": "destroy"}}},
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


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot666_parse_and_skeleton():
    d = find(PROTO, "T1596")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1596
    parse_card(d, TABLES)


def test_pilot666_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1596)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot666_invalid_forms():
    bad = copy.deepcopy(FORM_1596)
    bad["abilities"][1]["effect"][1]["body"][0]["select"]["filter"]["pattern"] = "nonsense"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, hand):
    """ターン1に T1596 が T001 とバトルして勝つ。
    hand == [dm24bd1-013, dm24sd1-009, dmex04-043]: バトル勝利で1枚引き、
    may で B・A・D の dm24bd1-013／dmex04-043 だけが選択肢に出る
    （dm24sd1-009 はビートジョッキーだが B・A・D を持たないため出ない）。
    dm24bd1-013 を出すとターンの終わりに破壊される。
    hand == [dm24sd1-009]: B・A・D が無いので may に「はい」と答えても
    何も出ず、何も破壊されない。
    照合点は相手ターン2開始の charge 決定。
    """
    e = setup(rules,
              {"hand": list(hand), "mana": ["T001"] * 5,
               "bz": ["T1596"], "deck": ["T001"],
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
        # 相手の T001 は自分のターン1開始のアンタップを跨がないよう、
        # 最初の自分の決定が現れた時にタップする（第648弾と同型）
        if not st["tapped_late"] and d.get("player") == 0:
            st["tapped_late"] = True
            e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
        if kind == "charge" and d.get("player") == 1:
            # 相手ターン2開始。遅延破壊はターンの終わりに済んでいるはず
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
                assert "T1596" in _defns(e, "bz", 0), _defns(e, "bz", 0)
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
            # may（B・A・D を出すかどうか）
            assert not st["saw_may"], "may が2回出た"
            st["saw_may"] = True
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            # 手札からの選択: B・A・D の dm24bd1-013／dmex04-043 だけが
            # 選択肢にある（dm24sd1-009 はビートジョッキーだが B・A・D を
            # 持たない。引いた T001 もビートジョッキーではない）。
            # 候補が1枚だと決定が出ないため、観測用に B・A・D を2枚入れてある
            defns = [e.s.cards[o["cid"]].defn for o in d["options"]]
            assert set(defns) == {"dm24bd1-013", "dmex04-043"}, \
                f"選択肢が B・A・D だけになっていない: {defns}"
            e.answer([defns.index("dm24bd1-013")])
            st["picked"] = True
        elif kind == "attack" and d["player"] == 0:
            if not st["attacked"] and "attack:T1596:T001" in keys:
                e.answer([keys.index("attack:T1596:T001")])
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


def test_play_bad_beat_jockey_then_destroy_at_turn_end(rules):
    """バトル勝利で B・A・D のビートジョッキーだけが出て、ターンの終わりに破壊される。"""
    st = _run(rules, ["dm24bd1-013", "dm24sd1-009", "dmex04-043"])
    assert st["attacked"] and st["saw_may"] and st["picked"] and st["checked"]


def test_no_bad_in_hand_means_nothing_played(rules):
    """手札に B・A・D が無ければ may に「はい」と答えても何も出ない。"""
    st = _run(rules, ["dm24sd1-009"])
    assert st["attacked"] and st["saw_may"] and not st["picked"] and st["checked"]
