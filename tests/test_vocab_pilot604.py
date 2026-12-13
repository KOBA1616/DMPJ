"""語彙パイロット第604弾: distinct_cost_condition
（見た3枚のコストがすべて異なる場合に無料実行＋残りを
マナへ、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「すべて異なるコスト」は distinct_cost_count 式
  （第145弾・第603弾）で {distinct_cost_count:
  {ref: pile}} == 3。
- 「山札の上から３枚を表向きにする」は choose
  {from_top: 3, look: true, count: all,
  reveal: true} as pile（reveal は choose op の
  引数）。
- 「コスト９以下のエレメントを好きな数、コストを
  支払わずに実行してもよい」は choose {ref: pile,
  filter: {cost_le: 9}, count: any} as picks →
  play_free {ref: picks, count: all}（play_free の
  複数実行は第576弾の確立形。エレメントはタイプを
  限定しない）。
- 「残りをすべてマナゾーンに置く」は move
  {ref: pile, count: all, exclude: {ref: picks},
  to: mana, reason: put}（exclude は第633弾の
  確立形。実行されなかった分だけが残る）。
- 条件不成立なら pile は移動せず山札の上に残る。
- partial に構築済みの2能力（マッハファイターの
  attack_creature modify／ジャストダイバーの deny
  modify）はそのまま引き継ぐ。
- T1524 清永型: dm26sd1-u001 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1524 = ("ブロッカー マッハファイター "
             "ジャストダイバー（このクリーチャーが"
             "出た時、次の自分のターンのはじめまで、"
             "このクリーチャーは相手に選ばれず、"
             "攻撃されない）W・ブレイカー（この"
             "クリーチャーはシールドを２つブレイクする）"
             "このクリーチャーが攻撃する時、自分の"
             "山札の上から３枚を表向きにする。それらが"
             "すべて異なるコストなら、その中から"
             "コスト９以下のエレメントを好きな数、"
             "コストを支払わずに実行してもよい。"
             "残りをすべてマナゾーンに置く。")

_ATK_MOD = {"kind": "trigger",
            "when": {"event": "move", "to": "bz",
                     "subject": "self"},
            "effect": [{"op": "modify",
                        "select": {"ref": "self"},
                        "mod": {"allow": [
                            {"action": "attack_creature",
                             "other": {"tapped": False}}]},
                        "duration": "end_of_turn"}]}
_DIVER_MOD = {"kind": "trigger",
              "when": {"event": "move", "to": "bz",
                       "subject": "self"},
              "effect": [{"op": "modify",
                          "select": {"ref": "self"},
                          "mod": {"deny": ["be_chosen",
                                           "be_attacked"]},
                          "duration":
                          "until_next_own_turn_start"}]}

FORM_1524 = {
    "id": "T1524", "name": "T1524 清永型",
    "types": ["creature"],
    "civs": ["light", "water", "nature"], "cost": 6,
    "power": 8500,
    "races": ["ドリームメイト", "サムライ", "ウィザード"],
    "mana": 1, "keywords": ["blocker", "double_breaker"],
    "text": TEXT_1524,
    "abilities": [
        _ATK_MOD, _DIVER_MOD,
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 3, "look": True,
                         "count": "all"},
              "as": "pile", "reveal": True},
             {"op": "if",
              "cond": {"cmp": [{"distinct_cost_count":
                                {"ref": "pile"}}, "==", 3]},
              "then": [
                  {"op": "choose",
                   "select": {"ref": "pile",
                              "filter": {"cost_le": 9},
                              "count": "any"},
                   "as": "picks"},
                  {"op": "play_free",
                   "select": {"ref": "picks",
                              "count": "all"}},
                  {"op": "move",
                   "select": {"ref": "pile", "count": "all",
                              "exclude": {"ref": "picks"}},
                   "to": "mana", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot604_parse_and_skeleton():
    d = find(PROTO, "T1524")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1524
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _deck_top(e, n=3):
    return [e.s.cards[c].defn for c in e.zlist("deck", 0)[:n]]


def _attack_once(rules, deck, pick=None):
    """T1524 で1回攻撃し、ブレイクのシールド選択まで
    進めた局面と、無料実行の選択候補の履歴を返す。
    deck は scenario の指定（実際の山札は指定の
    逆順に積まれる）。"""
    e = setup(rules,
              {"bz": ["T1524"], "deck": deck,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    candidates = []
    for _ in range(300):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_shields":
            break
        if d["kind"] == "attack" and d["player"] == 0 \
                and "attack:T1524:player" in keys:
            e.answer([keys.index("attack:T1524:player")])
        elif d["kind"] == "choose_cards":
            candidates.append(
                [e.s.cards[o["cid"]].defn
                 for o in d["options"]])
            if pick:
                idx = [j for j, o in enumerate(d["options"])
                       if e.s.cards[o["cid"]].defn == pick]
                e.answer(idx)
            else:
                e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return e, candidates


def test_pilot604_distinct_costs_play_free_and_rest_to_mana(rules):
    """上3枚のコストがすべて異なれば（実際の上から
    T009/T001/T004）、好きな数を無料実行でき、
    残りはすべてマナゾーンに置かれる。"""
    e, cand = _attack_once(rules, ["T004", "T001", "T009"],
                           pick="T009")
    assert cand and sorted(cand[0]) == ["T001", "T004", "T009"]
    assert "T009" in _defns(e, "bz", 0)
    assert _defns(e, "mana", 0) == ["T001", "T004"]


def test_pilot604_distinct_costs_play_none(rules):
    """対照: 1枚も実行しなければ、3枚すべてが
    マナゾーンに置かれる。"""
    e, _ = _attack_once(rules, ["T004", "T001", "T009"])
    assert _defns(e, "mana", 0) == ["T001", "T004", "T009"]
    assert _defns(e, "bz", 0) == ["T1524"]


def test_pilot604_not_distinct_no_effect(rules):
    """対照: コストに重なりがあれば（実際の上から
    T004/T004/T009 で種類数2）、何も起きず3枚は
    山札の上に残る。"""
    e, cand = _attack_once(rules, ["T009", "T004", "T004"])
    assert cand == []
    assert _deck_top(e) == ["T004", "T004", "T009"]
    assert _defns(e, "mana", 0) == []


def test_pilot604_cost_over_nine_not_playable(rules):
    """コスト10以上のカード（T1522、コスト25）は
    無料実行の候補に入らない。実行しなければ
    マナゾーンに置かれる。"""
    e, cand = _attack_once(rules, ["T001", "T009", "T1522"])
    assert cand and sorted(cand[0]) == ["T001", "T009"]
    assert _defns(e, "mana", 0) == ["T001", "T009", "T1522"]
    assert "T1522" not in _defns(e, "bz", 0)
