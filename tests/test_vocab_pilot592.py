"""語彙パイロット第592弾: cost_comparison_with_variable
（このクリーチャーがアンタップした時、自分の手札を
１枚捨ててもよい。そうしたら、その捨てた手札より
コストが小さい相手のクリーチャーを１体選び、破壊
する、pure 1件）。

新語彙なし。部品はすべて確立済み:
- CIP「自分のシールドを１つ手札に加える。ただし、
  その『S・トリガー』は使えない」は move
  {zone: shield, owner: you, count: 1} → hand
  reason: break（dm24ex3-070 の登録形。「S・
  トリガー」はブレイクの流れでしか宣言が起きない
  ため自動的に満たされる）。
- 「アンタップした時」は when {event: untap,
  subject: self}（dm24ex3-070 の先例。第576弾）。
- 「手札を１枚捨ててもよい。そうしたら」は may の
  中に discard {zone: hand, owner: you, count: 1}
  as: d（dm24rp3-069 コアゲの確立形。捨てたカード
  は discard の as で変数に保持できる）。
- 「その捨てた手札よりコストが小さい」は destroy
  の filter に cost_le: {sum: [{cost_of: d}, -1]}
  （第589弾の cost_le 式と同型。cost_of に discard
  で束縛した変数を渡す形は登録先例あり）。捨てて
  いなければ destroy が走らないよう、destroy は
  op: if {exists: {ref: d}} の then に置く
  （コアゲの exists {ref: d} 分岐と同型）。
残っていた dm24ex3-029 は「捨てたカードのコストと
比較する filter を表す語彙が無い」とされたドリフト
で、フィルタ値に cost_of の式を書けるようになった
ことで正確に表せる。
- T1512 ケンスケ型: dm24ex3-029 と同形。
踏み台: T1442（火マナ役）/ T068（コスト3・捨て札
役と相手役）/ T001（コスト2・相手役と盾役）/
T112（コスト5・相手役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1512 = ("このクリーチャーが出た時、自分のシールドを"
             "１つ手札に加える。ただし、その「S・トリガー」は"
             "使えない。\n"
             "このクリーチャーがアンタップした時、自分の手札を"
             "１枚捨ててもよい。そうしたら、その捨てた手札より"
             "コストが小さい相手のクリーチャーを１体選び、"
             "破壊する。")

FORM_1512 = {
    "id": "T1512", "name": "T1512 ケンスケ型",
    "types": ["creature"], "civs": ["fire"], "cost": 2,
    "power": 3000, "races": ["ゼノパーツ"], "mana": 1,
    "text": TEXT_1512,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "shield", "owner": "you",
                         "count": 1},
              "to": "hand", "reason": "break"}]},
        {"kind": "trigger",
         "when": {"event": "untap", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "discard",
                   "select": {"zone": "hand", "owner": "you",
                              "count": 1},
                   "as": "d"},
                  {"op": "if",
                   "cond": {"exists": {"ref": "d"}},
                   "then": [
                       {"op": "destroy",
                        "select": {
                            "zone": "bz", "owner": "opp",
                            "filter": {
                                "types": ["creature"],
                                "cost_le": {"sum": [
                                    {"cost_of": "d"}, -1]}},
                            "count": 1}}]}]}]}],
}


def test_pilot592_parse_and_skeleton():
    d = find(PROTO, "T1512")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1512
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_pilot592_cip_shield_to_hand(rules):
    """召喚すると CIP で自分のシールド１つが手札に
    加わる（シールド５→４、手札に盾の T001）。"""
    e = setup(rules,
              {"hand": ["T1512"], "mana": ["T1442", "T1442"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:T1512" in keys:
            e.answer([keys.index("play:T1512")])
            played = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert len(e.zlist("shield", 0)) == 4
    assert _defns(e, "hand", 0) == ["T001"]
    assert _defns(e, "bz", 0) == ["T1512"]


def _run_untap(rules, opp_bz, accept=True):
    """T1512 でターン１にプレイヤーを攻撃してタップし、
    ターン２のはじめのアンタップ誘発を処理する。
    捨て札は手札の T068（コスト3）を選ぶ。自分の
    ２回目の charge 決定で止める。"""
    e = setup(rules,
              {"bz": ["T1512"], "hand": ["T068"],
               "shield": ["T001"] * 5},
              {"bz": opp_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    own_charges = 0
    offered = {"seen": False}
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge":
            if d["player"] == 0:
                own_charges += 1
                if own_charges == 2:
                    return e, offered["seen"]
            e.answer([d["options"].index(
                next(o for o in d["options"]
                     if o["key"] == "pass"))])
            continue
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and "attack:T1512:player" in keys:
            e.answer([keys.index("attack:T1512:player")])
            attacked = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            offered["seen"] = True
            want = "yes" if accept else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "choose_cards":
            hand_opts = [i for i, o in enumerate(d["options"])
                         if o.get("cid") is not None
                         and e.s.cards[o["cid"]].zone == "hand"
                         and e.s.cards[o["cid"]].controller == 0]
            foe_opts = [i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].zone == "bz"
                        and e.s.cards[o["cid"]].controller == 1]
            if hand_opts:
                pick = next(i for i in hand_opts
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == "T068")
                e.answer([pick])
            elif foe_opts:
                e.answer([foe_opts[0]])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def test_pilot592_untap_discard_and_destroy_smaller(rules):
    """アンタップ誘発: コスト3の T068 を捨てると、
    それよりコストが小さい相手の T001（コスト2）だけ
    が破壊でき、同コストの T068 は破壊できない。"""
    e, offered = _run_untap(rules, ["T001", "T068"])
    assert offered
    assert _defns(e, "bz", 1) == ["T068"]
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "graveyard", 0) == ["T068"]
    assert _defns(e, "hand", 0) == ["T001"]


def test_pilot592_untap_decline(rules):
    """対照: may を断れば捨てず破壊もしない。"""
    e, offered = _run_untap(rules, ["T001", "T068"], accept=False)
    assert offered
    assert _defns(e, "bz", 1) == ["T001", "T068"]
    assert _defns(e, "graveyard", 0) == []
    assert _defns(e, "graveyard", 1) == []
    assert _defns(e, "hand", 0) == ["T001", "T068"]


def test_pilot592_untap_no_qualifying_target(rules):
    """対照: 捨てても、捨てたカードよりコストが小さい
    相手クリーチャーがいなければ破壊は起きない
    （相手はコスト5の T112 のみ）。"""
    e, offered = _run_untap(rules, ["T112"])
    assert offered
    assert _defns(e, "bz", 1) == ["T112"]
    assert _defns(e, "graveyard", 0) == ["T068"]
    assert _defns(e, "graveyard", 1) == []
