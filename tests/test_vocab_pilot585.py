"""語彙パイロット第585弾: same_cost_bounce
（表向きにしたカードと同じコストの相手のクリーチャーを
手札に戻す、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 出た時の「山札の上から６枚を見る→２枚を手札→残りを
  好きな順序で山札の下」は choose {from_top: 6, look: true,
  count: all} as pile → move {ref: pile, count: 2} to hand
  （reason: draw）→ move {ref: pile, count: all} to deck
  （reason: put, position: bottom, order: choose）の確立形
  （第548弾の竪琴魚形＋dm23rp1-071 の order: choose）。
- 「自分の手札を１枚表向きにしてもよい。そうしたら」は
  may [choose {zone: hand, count: 1, reveal: true} as shown]
  （第557弾の reveal choose）。
- 「その表向きにしたカードと同じコスト」はフィルタの
  cost_le / cost_ge（FILTER_EXPR_KEYS で式値を取る）に
  {cost_of: shown} を同値で対に書く形。同弾の先例として
  第569弾は power_le に {power_of} の式を書いた。
- ジャストダイバーは partial 構築済みの modify deny
  （be_chosen / be_attacked、until_next_own_turn_start）。
残っていた dm26sd1-q003 は cost_of の式をフィルタ値に
書けるようになる前に「同じコストを参照する処理は語彙が
無い」とされたドリフト。
- T1505 レイクポーチャー型: dm26sd1-q003 と同形。
踏み台: T001（コスト2の山札・手札・マナ・盾役）/
T068（コスト3の相手クリーチャー・公開役）/
T142（コスト7の相手クリーチャー）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1505 = ("ブロッカー（このクリーチャーをタップして、相手"
             "クリーチャーの攻撃先をこのクリーチャーに変更して"
             "もよい）\n"
             "ジャストダイバー（このクリーチャーが出た時、次の"
             "自分のターンのはじめまで、このクリーチャーは相手に"
             "選ばれず、攻撃されない）\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "このクリーチャーが出た時、自分の山札の上から"
             "６枚を見る。その中から２枚を手札に加え、残りを"
             "好きな順序で山札の下に置く。その後、自分の手札を"
             "１枚表向きにしてもよい。そうしたら、その表向きに"
             "したカードと同じコストの相手のクリーチャーを"
             "１体選び、持ち主の手札に戻す。")

_EQ_SHOWN = {"cost_of": "shown"}

FORM_1505 = {
    "id": "T1505", "name": "T1505 レイクポーチャー型",
    "types": ["creature"], "civs": ["water"], "cost": 5,
    "power": 8000, "races": ["ジャイアント・ドラゴン"],
    "mana": 1, "keywords": ["blocker", "double_breaker"],
    "text": TEXT_1505,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"deny": ["be_chosen", "be_attacked"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 6, "look": True, "count": "all"},
              "as": "pile"},
             {"op": "move",
              "select": {"ref": "pile", "count": 2},
              "to": "hand", "reason": "draw"},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "deck", "reason": "put",
              "position": "bottom", "order": "choose"},
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "hand", "owner": "you",
                             "count": 1},
                  "reveal": True, "as": "shown"},
                 {"op": "choose",
                  "select": {"zone": "bz", "owner": "opp",
                             "filter": {"types": ["creature"],
                                        "cost_le": _EQ_SHOWN,
                                        "cost_ge": _EQ_SHOWN},
                             "count": 1},
                  "as": "tgt"},
                 {"op": "move",
                  "select": {"ref": "tgt"},
                  "to": "hand", "reason": "return"}]}]}],
}


def test_pilot585_parse_and_skeleton():
    d = find(PROTO, "T1505")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1505
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _run(rules, reveal_defn, accept=True):
    """T1505 を召喚し CIP を処理する。reveal_defn の手札を
    公開し、相手の charge 決定（自分のターン終了）で止める。
    戻り値: (engine, may が提示されたか)。"""
    e = setup(rules,
              {"hand": ["T1505", "T068"],
               "mana": ["T1505", "T001", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068", "T142"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    offered = {"seen": False}
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return e, offered["seen"]
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:T1505" in keys:
            e.answer([keys.index("play:T1505")])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            offered["seen"] = True
            want = "yes" if accept else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "choose_cards":
            hand_opts = [i for i, o in enumerate(d["options"])
                         if o.get("cid") is not None
                         and e.s.cards[o["cid"]].zone == "hand"
                         and e.s.cards[o["cid"]].controller == 0]
            if hand_opts:
                # 公開の選択: reveal_defn を選ぶ
                pick = next(i for i in hand_opts
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == reveal_defn)
                e.answer([pick])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot585_bounce_same_cost(rules):
    """コスト3の T068 を公開すると、同じコスト3の相手の
    T068 だけが手札に戻る（コスト7の T142 は残る）。
    CIP の引きも確認: 手札は公開役＋引いた2枚、山札は
    ６枚減る。"""
    e, offered = _run(rules, "T068")
    assert offered
    assert _defns(e, "bz", 1) == ["T142"]
    # 相手の手札: 戻った T068＋ターン開始ドローの T001
    assert _defns(e, "hand", 1) == ["T001", "T068"]
    assert _defns(e, "hand", 0) == ["T001", "T001", "T068"]
    assert len(e.zlist("deck", 0)) == 18  # 20－手札に加えた2枚（残り4枚は山札の下）


def test_pilot585_no_match_no_bounce(rules):
    """対照: コスト2の T001 を公開すると、相手にコスト2の
    クリーチャーがいないため何も戻らない。"""
    e, offered = _run(rules, "T001")
    assert offered
    assert _defns(e, "bz", 1) == ["T068", "T142"]
    # 相手の手札はターン開始ドローの T001 のみ
    assert _defns(e, "hand", 1) == ["T001"]


def test_pilot585_decline_reveal(rules):
    """対照: may を断れば公開もバウンスも起きない
    （CIP の引きだけは起きる）。"""
    e, offered = _run(rules, "T068", accept=False)
    assert offered
    assert _defns(e, "bz", 1) == ["T068", "T142"]
    assert _defns(e, "hand", 1) == ["T001"]
    assert _defns(e, "hand", 0) == ["T001", "T001", "T068"]
    assert len(e.zlist("deck", 0)) == 18  # 20－手札に加えた2枚（残り4枚は山札の下）
