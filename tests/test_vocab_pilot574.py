"""語彙パイロット第574弾: turn_history_discard
（各ターンの終わりに、このターン、相手が自身の手札を捨てて
いれば、自分のマナゾーンのカードを１枚、裏向きにしてもよい、
pure 1件）。

新規語彙は足さない:
- 「このターン、相手が自身の手札を捨てていれば」は履歴式
  turn_count {kind: discard, owner: opp} >= 1。kind: discard は
  convert_cards.py の履歴 kind 列挙にあり、登録先例でも
  使われている確立形（turn_history_* の語彙は作らない）。
- 「各ターンの終わりに」は when {event: turn_end}（player を
  付けない形が登録先例にある）。
- 「自分のマナゾーンのカードを１枚、裏向きにしてもよい」は
  may [flip_down {select: {zone: mana, owner: you, count: 1}}]
  （dm23ex3-055 の登録形と同形。既にマナにあるカードを
  裏向きにするのは flip_down op、第494弾の申し送り）。
- 出た時の「相手の手札を１枚見ないで選び、捨てさせる」は
  discard {select: {zone: hand, owner: opp, count: 1,
  chooser: random}}（第566弾の確立形）。
残っていた dm23ex3-040 は、見送り理由だった face_down 系の
機構が第494弾で確立したあとも残っていたドリフト。
- T1493 パラノーマル型: dm23ex3-040 と同形。
踏み台: T001（自分の手札・山札／相手の手札）/ T1445（闇マナ役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1493 = ("ブロッカー（このクリーチャーをタップして、相手"
             "クリーチャーの攻撃先をこのクリーチャーに変更しても"
             "よい）\n"
             "このクリーチャーが出た時、相手の手札を１枚見ないで"
             "選び、捨てさせる。\n"
             "各ターンの終わりに、このターン、相手が自身の手札を"
             "捨てていれば、自分のマナゾーンのカードを１枚、"
             "裏向きにしてもよい。（マナゾーンにある裏向きの"
             "カードは、マナの数字が１の無色カードとして扱う。"
             "その持ち主はそれをいつでも見てもよい）")

FORM_1493 = {
    "id": "T1493", "name": "T1493 パラノーマル型",
    "types": ["creature"], "civs": ["darkness"], "cost": 3,
    "power": 2000, "races": ["オラクル・セレス", "ヒューマノイド"],
    "mana": 1, "keywords": ["blocker"], "text": TEXT_1493,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "discard",
              "select": {"zone": "hand", "owner": "opp", "count": 1,
                         "chooser": "random"}}]},
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"cmp": [{"turn_count": {"kind": "discard",
                                         "owner": "opp"}}, ">=", 1]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "flip_down",
                   "select": {"zone": "mana", "owner": "you",
                              "count": 1}}]}]}],
}


def test_pilot574_parse_and_skeleton():
    d = find(PROTO, "T1493")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1493
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _face_down_mana(e, p=0):
    return [c for c in e.zlist("mana", p)
            if e.s.cards[c].controller == p
            and e.s.cards[c].face_down]


def _run_until_opp_charge(e, plays=(), may_yes=True):
    """相手の charge 決定（＝自分のターンが終わった直後）まで
    進める。may の諮問には may_yes で応える。"""
    played = []
    first = True
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return played
        first = False
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            hit = next((p for p in plays
                        if p not in played
                        and f"play:{p}" in keys), None)
            if hit is not None:
                e.answer([keys.index(f"play:{hit}")])
                played.append(hit)
                continue
        if d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no":
            want = "yes" if may_yes else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot574_cip_discard_enables_turn_end_flip(rules):
    """出した時のランダムハンデスで相手がこのターン手札を
    捨てたため、ターン終わりに自分のマナを１枚裏向きにできる。"""
    e = setup(rules,
              {"hand": ["T1493", "T001", "T001"],
               "mana": ["T1445", "T001", "T001", "T001"], "shield": ["T001"] * 5},
              {"hand": ["T001", "T001"], "shield": ["T001"] * 5})
    played = _run_until_opp_charge(e, plays=("T1493",))
    assert played == ["T1493"]
    # 相手の手札は2→1（ハンデス）→2（相手ターン開始ドロー）
    assert len(_defns(e, "hand", 1)) == 2
    assert len(_defns(e, "graveyard", 1)) == 1
    assert len(_face_down_mana(e)) == 1


def test_pilot574_may_decline_keeps_mana_face_up(rules):
    """対照: may を断れば裏向きにならない。"""
    e = setup(rules,
              {"hand": ["T1493", "T001", "T001"],
               "mana": ["T1445", "T001", "T001", "T001"], "shield": ["T001"] * 5},
              {"hand": ["T001", "T001"], "shield": ["T001"] * 5})
    _run_until_opp_charge(e, plays=("T1493",), may_yes=False)
    assert len(_defns(e, "graveyard", 1)) == 1
    assert _face_down_mana(e) == []


def test_pilot574_no_flip_without_opponent_discard(rules):
    """対照: 場に出た状態で始まり、相手がこのターン手札を
    捨てていなければ、ターン終わりに諮問自体が出ない。"""
    e = setup(rules,
              {"bz": ["T1493"], "mana": ["T1445", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T001", "T001"], "shield": ["T001"] * 5})
    _run_until_opp_charge(e)
    # 相手の手札は2→3（相手ターン開始ドローのみ。捨てていない）
    assert len(_defns(e, "hand", 1)) == 3
    assert _face_down_mana(e) == []
    assert "T1493" in _defns(e, "bz", 0)
