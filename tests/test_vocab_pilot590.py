"""語彙パイロット第590弾: filter_by_chosen_card_cost
（手札を1枚表向きにし、そのカードのコスト以下の相手の
クリーチャーをすべてタップする。見せたカードがゼニス・
クリーチャーなら次の相手のターンのはじめにアンタップ
しない、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「自分の手札を1枚表向きにする」は choose {zone: hand,
  count: 1, reveal: true} as shown（第585弾の確立形。
  本カードは「てもよい」が無いため may で包まない）。
- 「そのカードのコスト以下」はフィルタの cost_le に
  {cost_of: shown}（第585・586・588・589弾で確立した
  式値フィルタ）。
- 「ゼニス・クリーチャーなら」は op if の cond に
  exists {ref: shown, filter: {types: [creature],
  race_has: ゼニス}}（exists＋ref は第613弾ほか）。
  op if は else を持つ（ops.py の @op("if")）。
- 「次の相手のターンのはじめにアンタップしない」は
  tap の no_untap_next: true（第596弾バラディオスの
  確立形）。ゼニスでない場合は通常の tap を else で実行。
残っていた dm23ex3-t04 は「選んだカードのコストを参照
するフィルタ上限を表す語彙が無い」とされたドリフトで、
cost_of の式をフィルタ値に書けるようになったことで
正確に表せる。S・トリガーは partial 構築済み
（keywords [s_trigger]）。
- T1510 ゼニスパーク型: dm23ex3-t04 と同形。
踏み台: T339（光マナ役）/ T787（ゼニス・コスト3の
公開役）/ T068（非ゼニス・コスト3の公開役）/
T112（コスト5の公開役・相手クリーチャー役）/
T001（コスト2の相手クリーチャー・山札役）/
T142（コスト7の相手クリーチャー）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1510 = ("S・トリガー（この呪文をシールドゾーンから"
             "手札に加える時、コストを支払わずにすぐ唱えてもよい）\n"
             "カードを１枚引く。その後、自分の手札を１枚表向きに"
             "する。そのカードのコスト以下の相手のクリーチャーを"
             "すべてタップする。見せたカードがゼニス・クリーチャー"
             "なら、タップしたクリーチャーは次の相手のターンの"
             "はじめにアンタップしない。")

_TAP_SEL = {"zone": "bz", "owner": "opp",
            "filter": {"types": ["creature"],
                       "cost_le": {"cost_of": "shown"}},
            "count": "all"}

FORM_1510 = {
    "id": "T1510", "name": "T1510 ゼニスパーク型",
    "types": ["spell"], "civs": ["light"], "cost": 6,
    "mana": 1, "keywords": ["s_trigger"],
    "text": TEXT_1510,
    "spell": [
        {"op": "draw", "count": 1},
        {"op": "choose",
         "select": {"zone": "hand", "owner": "you", "count": 1},
         "reveal": True, "as": "shown"},
        {"op": "if",
         "cond": {"exists": {"ref": "shown",
                             "filter": {"types": ["creature"],
                                        "race_has": "ゼニス"}}},
         "then": [{"op": "tap", "select": _TAP_SEL,
                   "no_untap_next": True}],
         "else": [{"op": "tap", "select": _TAP_SEL}]}],
}


def test_pilot590_parse_and_skeleton():
    d = find(PROTO, "T1510")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1510
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _tapped(e, p):
    return {e.s.cards[c].defn: e.s.cards[c].tapped
            for c in e.zlist("bz", p)
            if e.s.cards[c].controller == p}


def _run(rules, shown_defn, until="resolved"):
    """T1510 を唱え、shown_defn を公開する。until="resolved"
    は解決後の自分の攻撃決定で止め（相手ターン開始の
    アンタップより前）、"opp_charge" は相手の charge
    決定（相手ターン開始のアンタップ後）まで進める。
    自分の場の T001 は攻撃決定を発生させるための踏み台。"""
    e = setup(rules,
              {"hand": ["T1510", shown_defn],
               "mana": ["T339"] * 6,
               "bz": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T112", "T142"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    revealed = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if until == "opp_charge" and d["kind"] == "charge" \
                and d["player"] == 1:
            return e
        if until == "resolved" and revealed \
                and d["kind"] == "attack" and d["player"] == 0:
            return e
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:T1510" in keys:
            e.answer([keys.index("play:T1510")])
            played = True
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            hand_opts = [i for i, o in enumerate(d["options"])
                         if o.get("cid") is not None
                         and e.s.cards[o["cid"]].zone == "hand"
                         and e.s.cards[o["cid"]].controller == 0]
            if hand_opts and played and not revealed:
                pick = next(i for i in hand_opts
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == shown_defn)
                e.answer([pick])
                revealed = True
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止条件に到達しなかった")


def test_pilot590_zenith_shown_taps_and_freezes(rules):
    """ゼニス（T787・コスト3）を公開すると、コスト3以下の
    相手クリーチャー（T001・コスト2）だけがタップし、
    次の相手のターンのはじめにもアンタップしない。
    ドローと公開後の手札も確認する。"""
    e = _run(rules, "T787", until="resolved")
    assert _tapped(e, 1) == {"T001": True, "T112": False,
                             "T142": False}
    assert _defns(e, "hand", 0) == ["T001", "T787"]
    assert _defns(e, "graveyard", 0) == ["T1510"]
    e = _run(rules, "T787", until="opp_charge")
    assert _tapped(e, 1) == {"T001": True, "T112": False,
                             "T142": False}


def test_pilot590_non_zenith_shown_taps_only(rules):
    """対照: 非ゼニス（T068・コスト3）を公開すると
    T001 はタップするが、相手ターン開始でアンタップする
    （フリーズしない）。"""
    e = _run(rules, "T068", until="resolved")
    assert _tapped(e, 1) == {"T001": True, "T112": False,
                             "T142": False}
    e = _run(rules, "T068", until="opp_charge")
    assert _tapped(e, 1) == {"T001": False, "T112": False,
                             "T142": False}


def test_pilot590_cost_boundary(rules):
    """コスト5（T112）を公開すると、コスト5以下の
    T001 と T112 がタップし、コスト7の T142 はタップ
    しない（「以下」の境界）。"""
    e = _run(rules, "T112", until="resolved")
    assert _tapped(e, 1) == {"T001": True, "T112": True,
                             "T142": False}
