"""語彙パイロット第570弾の実カード parse テスト（ラウンド604で登録）。

each_player_mana_put 家族:
- dm24bd5-040 Disミン: 出た時、各プレイヤーは自身の山札の上から
  1枚目を、それぞれのマナゾーンにタップして置いてもよい。その後、
  こうしてマナゾーンにカードを置いた相手1人につき、自分の山札の
  上から1枚目をタップしてマナゾーンに置く。
実挙動は実カード自身で固定する（観測は CIP 解決直後の自分の
攻撃決定で止める。bz の T001 がその踏み台）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_MOVE = {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "mana", "reason": "put", "tapped": True}

FORM = {
    "id": "dm24bd5-040", "name": "Disミン",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 2000, "races": ["スノーフェアリー", "ディスタス"],
    "mana": 1,
    "text": ("このクリーチャーが出た時、各プレイヤーは自身の山札の"
             "上から１枚目を、それぞれのマナゾーンにタップして"
             "置いてもよい。その後、こうしてマナゾーンにカードを"
             "置いた相手１人につき、自分の山札の上から１枚目を"
             "タップしてマナゾーンに置く。"),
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


def test_040_registered_form():
    d = find(CONV, "dm24bd5-040")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dm23bd5-008"]
    parse_card(d, TABLES)


def _mana(e, p):
    return [(e.s.cards[c].defn, e.s.cards[c].tapped)
            for c in e.zlist("mana", p)]


def _play_and_answer(e, answers):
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
                and "play:dm24bd5-040" in keys:
            e.answer([keys.index("play:dm24bd5-040")])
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


def _setup():
    rules = full_rules()
    return setup(rules,
                 {"hand": ["dm24bd5-040"], "mana": ["T001"] * 4,
                  "bz": ["T001"], "shield": ["T001"] * 5},
                 {"shield": ["T001"] * 5})


def test_040_both_put_then_extra():
    """実カード: 両者が置くと自分は2枚・相手は1枚、タップして置く。"""
    e = _setup()
    _play_and_answer(e, {0: True, 1: True})
    mine = _mana(e, 0)
    assert len(mine) == 6
    assert [t for _, t in mine[4:]] == [True, True]
    theirs = _mana(e, 1)
    assert len(theirs) == 1 and theirs[0][1] is True
    assert len(e.zlist("deck", 0)) == 18
    assert len(e.zlist("deck", 1)) == 19


def test_040_opp_declines_no_extra():
    """実カード: 相手が置かなければ追加分は出ない。"""
    e = _setup()
    _play_and_answer(e, {0: True, 1: False})
    mine = _mana(e, 0)
    assert len(mine) == 5
    assert mine[4][1] is True
    assert _mana(e, 1) == []
    assert len(e.zlist("deck", 0)) == 19
    assert len(e.zlist("deck", 1)) == 20
