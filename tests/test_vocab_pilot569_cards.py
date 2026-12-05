"""語彙パイロット第569弾の実カード parse テスト（ラウンド603で登録）。

tap_all_weaker_than_chosen 家族:
- dm22ex1-059 偽りの名 iFormula X / クリスティナ・フォール
  （ツインパクト。クリーチャー面: W・ブレイカー＋タップ状態と
  手札10枚以上での勝利条件。呪文面: 自分のクリーチャーを1体
  タップし、それよりパワーが小さい相手のクリーチャーをすべて
  タップする）
実挙動は踏み台の proto（T1251 パワー6000 / T1250 パワー7000 /
T001 パワー2000）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

TEXT = ("偽りの名 iFormula X： W・ブレイカー（このクリーチャーは"
        "シールドを２つブレイクする）\n"
        "自分のターンの終わりに、このクリーチャーがタップしていて、"
        "自分の手札が10枚以上あれば、自分はゲームに勝つ。"
        "／クリスティナ・フォール： 自分のクリーチャーを１体、"
        "タップする。その後、それよりパワーが小さい相手の"
        "クリーチャーをすべてタップする。")

FORM = {
    "id": "dm22ex1-059",
    "name": "偽りの名 iFormula X / クリスティナ・フォール",
    "faces": [
        {"name": "偽りの名 iFormula X",
         "types": ["creature"], "civs": ["water"], "cost": 7,
         "power": 6000, "races": ["グレートメカオー", "アンノウン"],
         "mana": 1, "keywords": ["double_breaker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "turn_end", "player": "you"},
              "if": {"all": [
                  {"exists": {"ref": "self",
                              "filter": {"tapped": True}}},
                  {"cmp": [{"count": {"zone": "hand", "owner": "you"}},
                           ">=", 10]}]},
              "effect": [{"op": "win"}]}]},
        {"name": "クリスティナ・フォール",
         "types": ["spell"], "civs": ["light"], "cost": 1, "mana": 1,
         "spell": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]}, "count": 1},
              "as": "chosen"},
             {"op": "tap", "select": {"ref": "chosen"}},
             {"op": "tap",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "chosen"}},
                                        -1]}},
                         "count": "all"}}]},
    ],
    "text": TEXT,
}


def test_059_registered_form():
    d = find(CONV, "dm22ex1-059")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert "aliases" not in d["source"]
    parse_card(d, TABLES)


def _tapped(e, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist("bz", p)
            if e.s.cards[c].defn == defn
            and e.s.cards[c].controller == p]


def test_059_spell_taps_only_weaker():
    """実カード呪文面: 自分のパワー6000をタップすると相手の
    パワー2000だけがタップする。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm22ex1-059"], "mana": ["T1446"],
               "bz": ["T1251", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T001", "T1251", "T1250"],
               "shield": ["T001"] * 5})
    cast = False
    for _ in range(300):
        if cast and _tapped(e, 0, "T1251") == [True]:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and not cast \
                and "play:dm22ex1-059:1" in keys:
            e.answer([keys.index("play:dm22ex1-059:1")])
            cast = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == "T1251"), None)
            e.answer([hit] if hit is not None
                     else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert cast
    assert _tapped(e, 0, "T1251") == [True]
    assert _tapped(e, 0, "T001") == [False]
    assert _tapped(e, 1, "T001") == [True]
    assert _tapped(e, 1, "T1251") == [False]
    assert _tapped(e, 1, "T1250") == [False]


def test_059_win_when_tapped_and_hand10():
    """実カード: 攻撃してタップした状態＋手札10枚でターン終了時に勝つ。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm22ex1-059"], "hand": ["T001"] * 10,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    attacked = False
    for _ in range(400):
        if e.s.result is not None:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and not attacked \
                and "attack:dm22ex1-059:player" in keys:
            e.answer([keys.index("attack:dm22ex1-059:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] in ("choose_shields", "choose_cards",
                           "choose_breaker"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert attacked
    assert e.s.result is not None
    assert e.s.result["winner"] == 0
    assert e.s.result["reason"] == "effect"
