"""語彙パイロット第603弾: same_cost_condition
（見た3枚がすべて同じコストかどうかで分岐する、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「すべて同じコスト」は distinct_cost_count 式
  （第145弾）で {distinct_cost_count: {ref: pile}}
  == 1。束縛した束への ref 指定は第587〜589弾の
  cost_of 式と同じ作法。
- 「山札の上から３枚を見る」は choose {from_top: 3,
  look: true, count: all} as pile（第619弾・
  dm22ex2-058 の先例形）。
- 「すべてのプレイヤーに見せてから自分の手札に
  加えてもよい」は may の body で choose {ref: pile,
  count: all, reveal: true}（reveal は choose op の
  引数で、束縛したカードを全プレイヤーに公開する）
  → move {to: hand, reason: return}。
- 「同じコストでなければ、好きな順序で山札の上に
  戻す」は move {to: deck, position: top,
  order: choose, reason: return}（order: choose は
  第619弾の確立形。異なる defn が2種以上の時だけ
  順序の諮問が出る）。
- may を拒否した場合は pile が移動せず山札の上に
  残る（look の束は移動しなければ元の位置に戻る）。
- T1523 ミセス・アクア型: dmr04-007 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1523 = ("このクリーチャーが攻撃する時、自分の"
             "山札の上から３枚を見る。それがすべて"
             "同じコストであれば、すべてのプレイヤーに"
             "見せてから自分の手札に加えてもよい。"
             "同じコストでなければ、好きな順序で"
             "山札の上に戻す。")

FORM_1523 = {
    "id": "T1523", "name": "T1523 ミセス・アクア型",
    "types": ["creature"], "civs": ["water"], "cost": 3,
    "power": 3000, "races": ["リキッド・ピープル", "ハンター"],
    "mana": 1, "text": TEXT_1523,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 3, "look": True,
                         "count": "all"},
              "as": "pile"},
             {"op": "if",
              "cond": {"cmp": [{"distinct_cost_count":
                                {"ref": "pile"}}, "==", 1]},
              "then": [
                  {"op": "may",
                   "body": [
                       {"op": "choose",
                        "select": {"ref": "pile",
                                   "count": "all"},
                        "as": "shown", "reveal": True},
                       {"op": "move",
                        "select": {"ref": "shown",
                                   "count": "all"},
                        "to": "hand", "reason": "return"}]}],
              "else": [
                  {"op": "move",
                   "select": {"ref": "pile", "count": "all"},
                   "to": "deck", "position": "top",
                   "order": "choose", "reason": "return"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot603_parse_and_skeleton():
    d = find(PROTO, "T1523")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1523
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _deck_top(e, n=3):
    return [e.s.cards[c].defn for c in e.zlist("deck", 0)[:n]]


def _attack_once(rules, deck, may_answer=None):
    """T1523 で1回攻撃し、攻撃誘発とブレイクの
    シールド選択（choose_shields）まで進めた局面を返す。
    deck は scenario の指定（実際の山札は指定の逆順に
    積まれる）。"""
    e = setup(rules,
              {"bz": ["T1523"], "deck": deck,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = saw_order = False
    for _ in range(200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_shields":
            break
        if d["kind"] == "attack" and d["player"] == 0 \
                and "attack:T1523:player" in keys:
            e.answer([keys.index("attack:T1523:player")])
        elif d["kind"] == "yes_no":
            saw_may = True
            e.answer([keys.index(may_answer or "yes")])
        elif d["kind"] == "order_cards":
            saw_order = True
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return e, saw_may, saw_order


def test_pilot603_same_cost_take_into_hand(rules):
    """上3枚がすべて同じコスト（T004×3）なら、見せて
    手札に加える諮問（yes_no）が出て、yes で3枚が
    手札に加わる。"""
    e, saw_may, saw_order = _attack_once(
        rules, ["T004", "T004", "T004"])
    assert saw_may and not saw_order
    assert _defns(e, "hand", 0).count("T004") == 3
    assert _deck_top(e).count("T004") == 0


def test_pilot603_same_cost_decline(rules):
    """対照: 同じコストでも may を拒否すれば手札に
    加わらず、3枚は山札の上に残る。"""
    e, saw_may, _ = _attack_once(
        rules, ["T004", "T004", "T004"], may_answer="no")
    assert saw_may
    assert _defns(e, "hand", 0).count("T004") == 0
    assert _deck_top(e) == ["T004", "T004", "T004"]


def test_pilot603_distinct_costs_return_in_order(rules):
    """上3枚のコストがすべて異なれば（実際の上から
    T009/T001/T004）、順序の諮問（order_cards）が
    出て、3枚は山札の上に戻る。手札には加わらない。"""
    e, saw_may, saw_order = _attack_once(
        rules, ["T004", "T001", "T009"])
    assert saw_order and not saw_may
    assert sorted(_deck_top(e)) == ["T001", "T004", "T009"]
    assert _defns(e, "hand", 0) == []
