"""語彙パイロット第578弾: trigger_when_drawn
（このカードを引いた時、このカード以外に手札が１枚も
なければ、表向きにしてもよい。そうしたら、相手の
クリーチャーを１体破壊する、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 引いたカード自身の誘発は zone: hand の trigger
  {when: {event: draw, subject: self}}。draw レコードは
  引いたカードを subject に持つ（events の drec 生成）。
  手札ゾーン誘発は第573弾の確立形。
- 「このカード以外に手札が１枚もない」は解決時の
  if {cmp: [{count: {zone: hand, owner: you}}, ==, 1]}
  （引いたカード自身を含む数え）。
- 「表向きにする」は choose {select: {ref: self},
  reveal: true}（choose の reveal は束縛したカードを
  全プレイヤーに公開する。バンドC1 U39）。may の中に
  公開＋破壊を入れることで「そうしたら」を表す。
- CIP の「相手は自身の手札をすべて捨てる」は
  choose {zone: hand, owner: opp, count: all} → move
  reason: discard（dm23rp4x-tr01 の確立形）。
- T1498 デストルツィオーネ型: dm22rp2x-tr4 と同形。
踏み台: T001（盾・相手クリーチャー・手札役）/
T1497（闇マナ役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1498 = ("このカードを引いた時、このカード以外に自分の"
             "手札が１枚もなければ、表向きにしてもよい。"
             "そうしたら、相手のクリーチャーを１体破壊する。\n"
             "このクリーチャーが出た時、相手は自身の手札を"
             "すべて捨てる。\n"
             "T・ブレイカー")

FORM_1498 = {
    "id": "T1498", "name": "T1498 デストルツィオーネ型",
    "types": ["creature"], "civs": ["darkness"], "cost": 10,
    "power": 17000, "races": ["デーモン・コマンド"], "mana": 1,
    "keywords": ["triple_breaker"],
    "text": TEXT_1498,
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "draw", "subject": "self"},
         "if": {"cmp": [{"count": {"zone": "hand",
                                   "owner": "you"}}, "==", 1]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"ref": "self"},
                   "as": "shown", "reveal": True},
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"]},
                              "count": 1}}]}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp",
                         "count": "all"},
              "as": "h"},
             {"op": "move",
              "select": {"ref": "h", "count": "all"},
              "to": "graveyard", "reason": "discard"}]}],
}


def test_pilot578_parse_and_skeleton():
    d = find(PROTO, "T1498")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1498
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, stop):
    """stop(e, d) が True になる決定の直前まで進める。
    may は常に yes、攻撃は常に pass。"""
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if stop(e, d):
            return d
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "charge":
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            hit = next((k for k in keys if k == "play:T1498"),
                       None)
            e.answer([keys.index(hit)] if hit
                     else [keys.index("pass")])
        elif d["kind"] == "attack":
            e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止条件に到達しなかった")


def test_pilot578_drawn_trigger_destroys(rules):
    """山札がすべて T1498（filler）。手札0枚からターン2の
    ドローで引くと誘発し、相手のクリーチャーを破壊する。
    相手は手札1枚持ちで自分のドロー誘発は出ない。"""
    e = setup(rules,
              {"shield": ["T001"] * 5},
              {"bz": ["T001"], "hand": ["T001"],
               "shield": ["T001"] * 5},
              filler="T1498")
    seen = {"p1charge": False}

    def stop(e, d):
        if d["kind"] == "charge" and d["player"] == 1:
            seen["p1charge"] = True
        return (seen["p1charge"] and d["kind"] == "charge"
                and d["player"] == 0)

    _drive(e, stop)
    assert _defns(e, "hand", 0) == ["T1498"]
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "graveyard", 1) == ["T001"]


def test_pilot578_no_trigger_with_other_hand_cards(rules):
    """対照: 手札に他のカードがある状態で引くと、引いた
    時点の手札が2枚になるため誘発しない。"""
    e = setup(rules,
              {"hand": ["T001"], "shield": ["T001"] * 5},
              {"bz": ["T001"], "hand": ["T001"],
               "shield": ["T001"] * 5},
              filler="T1498")
    seen = {"p1charge": False}

    def stop(e, d):
        if d["kind"] == "charge" and d["player"] == 1:
            seen["p1charge"] = True
        return (seen["p1charge"] and d["kind"] == "charge"
                and d["player"] == 0)

    _drive(e, stop)
    assert _defns(e, "hand", 0) == ["T001", "T1498"]
    assert _defns(e, "bz", 1) == ["T001"]
    assert _defns(e, "graveyard", 1) == []


def test_pilot578_cip_discards_opponent_hand(rules):
    """CIP: 召喚すると相手は手札をすべて捨てる。"""
    e = setup(rules,
              {"hand": ["T1498"],
               "mana": ["T1497"] + ["T001"] * 9,
               "shield": ["T001"] * 5},
              {"hand": ["T001", "T001"], "shield": ["T001"] * 5})

    def stop(e, d):
        # CIP は召喚の解決時に処理される。相手の最初の charge
        # 決定の時点では捨て終わっている（このクリーチャーは
        # 召喚酔いするため、自分の攻撃決定は現れない）。
        return d["kind"] == "charge" and d["player"] == 1

    _drive(e, stop)
    assert _defns(e, "bz", 0) == ["T1498"]
    # 相手の手札は CIP で全て捨てられ、残っているのは
    # 相手のターン開始ドローで引いた1枚だけ。
    assert _defns(e, "hand", 1) == ["T001"]
    assert _defns(e, "graveyard", 1) == ["T001", "T001"]
