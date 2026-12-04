"""語彙パイロット第492弾: break_all_except
（選んだ2つ以外のシールドをすべて
ブレイクする、pure 2件全件）— ドリフト
（choose＋exclude＋break の確立形）。

gap 名 break_all_except と partial の
注記「選択以外全ブレイクを表す語彙が
無い」は古い記録で、部品はすべて
確立済みだった:

- 「相手のシールドを２つ選ぶ」は
  choose {select: {zone: shield,
  owner: opp, count: 2}, as: keep}
  （シールド選択の確立形。候補が
  2つ未満なら選べる範囲で選ぶ）。
- 「それ以外のシールドをすべて
  ブレイクする」は、第482弾の
  selector の exclude {ref: keep} で
  残りのシールドを数える break
  {player: opp, count: {count:
  {zone: shield, owner: opp,
  exclude: {ref: keep}}}}。ブレイク
  するシールドの選択はブレイクする
  側が行うので、残す2つを選ぶ操作と
  結果の分割は一致する。
- マンハッタンの後段「自分の手札を
  １枚捨ててもよい。そうしたら、
  次のターン、相手は２体以上
  クリーチャーを出せない」は
  may [discard, enter_limit
  {player: opp, count: 1, until:
  opp_next_turn}]（第453弾の保留形）。
  Ｊ・Ｏ・Ｅ ２は partial の
  opt_reduce 確立形。

対象は pure 2件全件:
- dmr19-s07 音速 ソニックブーム
  （proto T1345 型、alias 無し）
- dm24ex3-rp3tr4 アイアン・マンハッタン
  （proto T1346 型、alias dm24rp3-tr04 /
  dmex19-s12 / dmrp05-s08 /
  promoy17-054 は独立行なし）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測）。

センサス（rejects 1,791件）: pure
1,645件 / multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()


def _cip(manhattan=False):
    eff = [{"op": "choose",
            "select": {"zone": "shield", "owner": "opp",
                       "count": 2},
            "as": "keep"},
           {"op": "break", "player": "opp",
            "count": {"count": {"zone": "shield", "owner": "opp",
                                "exclude": {"ref": "keep"}}}}]
    if manhattan:
        eff.append({"op": "may", "body": [
            {"op": "move",
             "select": {"zone": "hand", "owner": "you",
                        "count": 1},
             "to": "graveyard", "reason": "discard"},
            {"op": "enter_limit", "player": "opp", "count": 1,
             "until": "opp_next_turn"}]})
    return {"kind": "trigger",
            "when": {"event": "move", "to": "bz",
                     "subject": "self"},
            "effect": eff}


TEXT_S = ("スピードアタッカーW・ブレイカーこのクリーチャーが"
          "バトルゾーンに出た時、相手のシールドを２つ選ぶ。"
          "このクリーチャーは、それ以外の相手のシールドを"
          "すべてブレイクする。")
TEXT_M = ("Ｊ・Ｏ・Ｅ ２ (このクリーチャーの召喚コストを２少なく"
          "してもよい。そうしたら、このターンの終わりに、"
          "これを自分の山札の下に置く。下に置いたら、カードを"
          "１枚引く)\nスピードアタッカー　W・ブレイカー\n"
          "このクリーチャーが出た時、相手のシールドを２つ選ぶ。"
          "このクリーチャーは、相手のそれ以外のシールドを"
          "すべてブレイクする。その後、自分の手札を１枚捨てて"
          "もよい。そうしたら、次のターン、相手は２体以上"
          "クリーチャーを出せない。")

FORM_SONIC = {
    "id": "dmr19-s07", "name": "音速 ソニックブーム",
    "types": ["creature"],
    "civs": ["fire"],
    "cost": 8, "power": 8000,
    "races": ["ソニック・コマンド", "侵略者"],
    "mana": 1,
    "text": TEXT_S,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [_cip()]}

FORM_MANHATTAN = {
    "id": "dm24ex3-rp3tr4", "name": "アイアン・マンハッタン",
    "types": ["creature"],
    "civs": ["fire"],
    "cost": 9, "power": 8000,
    "races": ["ジョーカーズ"],
    "mana": 1,
    "text": TEXT_M,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": 2,
                                "then": "deck_bottom_draw"}}},
        _cip(True)]}

FORMS = {"dmr19-s07": FORM_SONIC,
         "dm24ex3-rp3tr4": FORM_MANHATTAN}
PROTO_OF = {"dmr19-s07": "T1345",
            "dm24ex3-rp3tr4": "T1346"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


# ---------- parse / validation ----------

def test_pilot492_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot492_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot492_invalid_forms():
    bad = copy.deepcopy(FORM_SONIC)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_MANHATTAN)
    bad["abilities"][1]["effect"][1]["count"]["count"][
        "bogus_key"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, play=None, stop=None, limit=1200):
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot492_sonic_breaks_all_but_two(rules):
    """ソニックブーム型: 出た時、相手の
    シールド5つのうち選んだ2つ以外が
    すべてブレイクされ、割れた3つは
    相手の手札に加わる。"""
    e = _build(rules,
               {"hand": ["T1345"], "mana": ["T005"] * 8,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    hand1 = len(e.zlist("hand", 1))
    _drive(e, play="T1345",
           stop=lambda e: len(e.zlist("shield", 1)) <= 2)
    assert len(e.zlist("shield", 1)) == 2
    assert len(e.zlist("hand", 1)) == hand1 + 3


def test_pilot492_manhattan_breaks_and_limits(rules):
    """マンハッタン型: 出た時、相手の
    シールドは2つだけ残り、手札を
    1枚捨てると相手への出場制限の
    保留（次の相手のターンに1体まで）
    が積まれる。"""
    e = _build(rules,
               {"hand": ["T1346", "T001"], "mana": ["T005"] * 9,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1346",
           stop=lambda e: len(e.zlist("shield", 1)) <= 2
           and len(e.s.enter_limits) >= 1)
    assert len(e.zlist("shield", 1)) == 2
    assert len(_defns(e, "graveyard", 0)) == 1  # 捨てた手札
    lim = e.s.enter_limits[-1]
    assert lim["player"] == 1 and lim["count"] == 1
