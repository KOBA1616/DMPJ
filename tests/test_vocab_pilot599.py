"""語彙パイロット第599弾: opponent_choice_discard
（相手の手札を見て1枚選び、相手がそのカードを捨てるか
どうかを選び、捨てない場合は残りの手札をすべて
捨てさせる、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 相手の手札を見て選ぶのは choose {zone: hand,
  owner: opp, look: true, count: 1}（dm24-053 の
  ハンデスと同形）。
- 「相手はそのカードを捨ててもよい。もし捨てない
  場合」は第96弾の may {player: opp, body, else}
  （op_may の player 引数＋else 分岐）。
- 「残りの手札をすべて」は discard（move
  reason: discard のマクロ）の select に zone 経路の
  exclude {ref: chosen} を付ける（第482弾の
  selector exclude。除外部は {ref: 変数} でよい）。
- T1519 ファイナル・アンサー型: dm33-015 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1519 = ("相手の手札を見て、その中から１枚選ぶ。"
             "相手はそのカードを捨ててもよい。もしその"
             "カードを捨てない場合、残りの手札をすべて"
             "捨てさせる。")

FORM_1519 = {
    "id": "T1519", "name": "T1519 ファイナル・アンサー型",
    "types": ["spell"], "civs": ["darkness"], "cost": 3,
    "mana": 1, "text": TEXT_1519,
    "spell": [
        {"op": "choose",
         "select": {"zone": "hand", "owner": "opp",
                    "look": True, "count": 1},
         "as": "chosen"},
        {"op": "may", "player": "opp",
         "body": [{"op": "discard",
                   "select": {"ref": "chosen"}}],
         "else": [{"op": "discard",
                   "select": {"zone": "hand", "owner": "opp",
                              "count": "all",
                              "exclude": {"ref": "chosen"}}}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot599_parse_and_skeleton():
    d = find(PROTO, "T1519")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1519
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _cast(rules, opp_discards):
    """T1519 を唱え、相手の手札から T002 を選び、相手の
    may（捨てるか）を opp_discards で答える。相手の
    charge 決定まで進めた局面を返す。"""
    e = setup(rules,
              {"hand": ["T1519"], "bz": ["T001"],
               "mana": ["T008", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T001", "T002", "T003"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = chose = answered = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if answered and d["player"] == 0:
            # 呪文は解決済み。相手のターン開始ドローが
            # 混ざる前に、自分の次の決定で止める
            return e
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:T1519" in keys:
            e.answer([keys.index("play:T1519")])
            played = True
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and not chose:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T002"]
            assert idx, keys
            e.answer(idx[:1])
            chose = True
        elif d["kind"] == "yes_no" and d["player"] == 1:
            e.answer([keys.index("yes" if opp_discards else "no")])
            answered = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot599_opponent_discards_chosen(rules):
    """相手が選ばれた T002 を捨てることを選べば、
    捨てられるのは T002 だけで、残りの手札は残る。"""
    e = _cast(rules, opp_discards=True)
    assert _defns(e, "graveyard", 1) == ["T002"]
    assert _defns(e, "hand", 1) == ["T001", "T003"]


def test_pilot599_opponent_keeps_chosen_loses_rest(rules):
    """相手が T002 を捨てないことを選べば、残りの
    手札（T001 と T003）がすべて捨てられ、T002 は
    手札に残る。"""
    e = _cast(rules, opp_discards=False)
    assert _defns(e, "graveyard", 1) == ["T001", "T003"]
    assert _defns(e, "hand", 1) == ["T002"]
