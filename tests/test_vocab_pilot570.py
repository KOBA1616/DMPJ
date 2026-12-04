"""語彙パイロット第570弾: each_player_mana_put
（各プレイヤーが山札の上をマナに置いてもよく、置いた相手の数だけ
自分も置く、pure 1件）。

新規語彙は足さない:
- 「各プレイヤーは自身の山札の上から1枚目をマナゾーンにタップして
  置いてもよい」は自分の may と相手の opp_may を並べ、中身は
  move {select: {zone: deck, owner: you, from_top: 1}, to: mana,
  reason: put, tapped: true}（opp_may 内の you は相手を指す）。
- 「こうして置いた相手1人につき」は opp_may 内の move に as を
  付け、後段で op if {cmp: [{var: opp_put}, ">", 0]} を読む
  （env の vars は opp_may の子 env と共有される。2人戦では
  相手は1人なので 0/1 に縮退する）。
残っていた dm24bd5-040 は split がこの組み合わせを組まなかった
だけのドリフトだった。
- T1488 Disミン型: dm24bd5-040 と同形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1488 = ("このクリーチャーが出た時、各プレイヤーは自身の山札の"
             "上から１枚目を、それぞれのマナゾーンにタップして"
             "置いてもよい。その後、こうしてマナゾーンにカードを"
             "置いた相手１人につき、自分の山札の上から１枚目を"
             "タップしてマナゾーンに置く。")

_MOVE = {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "mana", "reason": "put", "tapped": True}

FORM_1488 = {
    "id": "T1488", "name": "T1488 Disミン型",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 2000, "races": ["スノーフェアリー", "ディスタス"],
    "mana": 1, "text": TEXT_1488,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may", "body": [dict(_MOVE)]},
             {"op": "opp_may",
              "body": [dict(_MOVE, **{"as": "opp_put"})]},
             {"op": "if",
              "cond": {"cmp": [{"var": "opp_put"}, ">", 0]},
              "then": [dict(_MOVE)]}]}],
}


def test_pilot570_parse_and_skeleton():
    d = find(PROTO, "T1488")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1488
    parse_card(d, TABLES)


def _mana(e, p):
    return [(e.s.cards[c].defn, e.s.cards[c].tapped)
            for c in e.zlist("mana", p)]


def _play_and_answer(e, answers):
    """T1488 を召喚し、CIP の yes_no 2件（自分→相手の順）を
    answers（{player: bool}）で答え、解決直後の自分の攻撃決定で
    止める（相手ターン開始のアンタップ／ドロー前で止めるため、
    置いたマナのタップ状態と山札枚数が保たれる）。"""
    played = False
    answered = 0
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        if played and answered == 2 and d["kind"] == "attack" \
                and d["player"] == 0:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and not played \
                and "play:T1488" in keys:
            e.answer([keys.index("play:T1488")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            want = "yes" if answers.get(d["player"], False) else "no"
            e.answer([keys.index(want)] if want in keys else [0])
            answered += 1
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played and answered == 2


def _setup(rules):
    # bz の T001 は CIP 解決直後に攻撃決定を出すための踏み台
    return setup(rules,
                 {"hand": ["T1488"], "mana": ["T001"] * 4,
                  "bz": ["T001"], "shield": ["T001"] * 5},
                 {"shield": ["T001"] * 5})


def test_pilot570_both_put_then_extra(rules):
    """両者が置く: 自分は自分の分＋相手の分の2枚、相手は1枚。
    置いた分はすべてタップ状態でマナに置かれる。"""
    e = _setup(rules)
    _play_and_answer(e, {0: True, 1: True})
    mine = _mana(e, 0)
    assert len(mine) == 6                       # 支払い4＋置いた2
    assert [t for _, t in mine[4:]] == [True, True]
    theirs = _mana(e, 1)
    assert len(theirs) == 1 and theirs[0][1] is True
    assert len(e.zlist("deck", 0)) == 18
    assert len(e.zlist("deck", 1)) == 19


def test_pilot570_opp_declines_no_extra(rules):
    """相手が置かない: 自分は自分の分1枚だけ（追加分は出ない）。"""
    e = _setup(rules)
    _play_and_answer(e, {0: True, 1: False})
    mine = _mana(e, 0)
    assert len(mine) == 5
    assert mine[4][1] is True
    assert _mana(e, 1) == []
    assert len(e.zlist("deck", 0)) == 19
    assert len(e.zlist("deck", 1)) == 20


def test_pilot570_you_decline_opp_puts(rules):
    """自分が置かず相手が置く: 追加分で自分も1枚置く。"""
    e = _setup(rules)
    _play_and_answer(e, {0: False, 1: True})
    mine = _mana(e, 0)
    assert len(mine) == 5                       # 支払い4＋追加分1
    assert mine[4][1] is True
    theirs = _mana(e, 1)
    assert len(theirs) == 1 and theirs[0][1] is True
    assert len(e.zlist("deck", 0)) == 19
    assert len(e.zlist("deck", 1)) == 19


def test_pilot570_both_decline(rules):
    """両者が置かない: 何も起きない。"""
    e = _setup(rules)
    _play_and_answer(e, {0: False, 1: False})
    assert len(_mana(e, 0)) == 4
    assert _mana(e, 1) == []
    assert len(e.zlist("deck", 0)) == 20
    assert len(e.zlist("deck", 1)) == 20
