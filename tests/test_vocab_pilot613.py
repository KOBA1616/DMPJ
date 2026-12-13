"""語彙パイロット第613弾: cost_eq_count
（マナゾーンの枚数よりコストが1大きいカードを
選ぶ、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 山札の上3枚を見るのは choose {zone: deck,
  from_top: 3, look: true, count: all, as: pile}
  （第603弾 dmr04-007 の登録形）。
- 「枚数より1大きいコスト」は同値フィルタの対
  cost_le / cost_ge に式 {sum: [{count:
  {zone: mana, owner: you}}, 1]} を書く形
  （FILTER_EXPR_KEYS で cost_le / cost_ge は
  式を値に取れる。第608弾の cost_of 式フィルタと
  同系）。
- 「選んでもよい」は choose の up_to: true、
  「相手に見せてから」は choose の reveal: true
  （第603弾の見せて手札に加える形）。
- 残りを好きな順序で山札の下に置くのは
  move {ref: pile, exclude: {ref: pick},
  to: deck, position: bottom, order: choose}
  （第603弾は position: top の同形）。
- T1533 スタートデッキ型: dmex08-135 と同形。
踏み台: dmex08-130《The タンタン漢》（コスト4の
実カード）、T1263（コスト7）、T009（コスト1）、
T1062（水のバニラ。支払い用の水マナ）。
scenario の deck 指定は逆順に積まれる（指定の
最後が山札の一番上）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1533 = (
    "自分の山札の上から３枚を見る。その中から、"
    "自分のマナゾーンにあるカードの枚数よりコストが"
    "１大きいカードを１枚選び、相手に見せてから自分の"
    "手札に加えてもよい。残りを好きな順序で山札の"
    "一番下に置く。")

_MANA_COUNT = {"count": {"zone": "mana", "owner": "you"}}
_TARGET = {"sum": [_MANA_COUNT, 1]}

FORM_1533 = {
    "id": "T1533", "name": "T1533 スタートデッキ型",
    "types": ["spell"], "civs": ["water"],
    "cost": 1, "mana": 1,
    "text": TEXT_1533,
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you",
                    "from_top": 3, "look": True,
                    "count": "all"},
         "as": "pile"},
        {"op": "choose",
         "select": {"ref": "pile",
                    "filter": {"cost_le": _TARGET,
                               "cost_ge": _TARGET},
                    "count": 1, "up_to": True},
         "as": "pick", "reveal": True},
        {"op": "move",
         "select": {"ref": "pick"},
         "to": "hand", "reason": "return"},
        {"op": "move",
         "select": {"ref": "pile", "count": "all",
                    "exclude": {"ref": "pick"}},
         "to": "deck", "position": "bottom",
         "order": "choose", "reason": "return"}],
}


@pytest.fixture(scope="module")
def rules():
    # 踏み台に実カード（converted）を使うため full_rules
    return full_rules()


def test_pilot613_parse_and_skeleton():
    d = find(PROTO, "T1533")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1533
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _deck(e, p=0):
    return [e.s.cards[c].defn for c in e.zlist("deck", p)]


def _cast(e, take, max_steps=400):
    """T1533 を唱え、選択では take に応じてコスト4の
    実カードを選ぶ／選ばない。解決後の相手の charge
    決定まで進める（攻撃役がいないため自分の attack
    決定は出ない）。"""
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if not played and d["kind"] == "main" \
                and d["player"] == 0 and "play:T1533" in keys:
            e.answer([keys.index("play:T1533")])
            played = True
        elif d["kind"] == "pay_mana":
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == "T1062"),
                       None)
            e.answer([idx] if idx is not None
                     else list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "dmex08-130"]
            if take and idx:
                e.answer(idx[:1])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([])
        elif d["kind"] == "order_cards":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("呪文の解決に到達しなかった")


def test_pilot613_take_matching_card(rules):
    """マナ3枚→コスト4が対象。上3枚（実際は上から
    タンタン漢／T001／T1263）のうちコスト4の
    タンタン漢を手札に加え、残り2枚は山札の下へ。"""
    e = setup(rules,
              {"hand": ["T1533"],
               "mana": ["T1062", "T001", "T001"],
               "deck": ["T1263", "T001", "dmex08-130"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _cast(e, take=True)
    assert "dmex08-130" in _defns(e, "hand", 0)
    deck = _deck(e)
    assert sorted(deck[-2:]) == ["T001", "T1263"]
    assert deck[0] == "T001"   # 4枚目はフィラー


def test_pilot613_decline_leaves_all_at_bottom(rules):
    """対照: 選ばなければ3枚とも山札の下へ行き、
    手札には加わらない。"""
    e = setup(rules,
              {"hand": ["T1533"],
               "mana": ["T1062", "T001", "T001"],
               "deck": ["T1263", "T001", "dmex08-130"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _cast(e, take=False)
    assert "dmex08-130" not in _defns(e, "hand", 0)
    deck = _deck(e)
    assert sorted(deck[-3:]) == ["T001", "T1263", "dmex08-130"]


def test_pilot613_no_matching_card(rules):
    """対照: 対象コストのカードが上3枚になければ
    何も手札に加わらず、3枚は山札の下へ。"""
    e = setup(rules,
              {"hand": ["T1533"],
               "mana": ["T1062", "T001", "T001"],
               "deck": ["T1263", "T001", "T009"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _cast(e, take=True)
    assert "T1263" not in _defns(e, "hand", 0)
    assert "T009" not in _defns(e, "hand", 0)
    deck = _deck(e)
    assert sorted(deck[-3:]) == ["T001", "T009", "T1263"]
