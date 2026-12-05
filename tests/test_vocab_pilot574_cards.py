"""語彙パイロット第574弾の実カード parse テスト（ラウンド608で登録）。

turn_history_discard 家族:
- dm23ex3-040 終斗なる牙 パラノーマル: ブロッカー。出た時、
  相手の手札を１枚見ないで選び、捨てさせる。各ターンの終わりに、
  このターン、相手が自身の手札を捨てていれば、自分のマナゾーンの
  カードを１枚、裏向きにしてもよい。
実挙動は踏み台の proto（T001 / T1445）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM = {
    "id": "dm23ex3-040", "name": "終斗なる牙 パラノーマル",
    "types": ["creature"], "civs": ["darkness"], "cost": 3,
    "power": 2000, "races": ["オラクル・セレス", "ヒューマノイド"],
    "mana": 1, "keywords": ["blocker"],
    "text": ("ブロッカー（このクリーチャーをタップして、相手"
             "クリーチャーの攻撃先をこのクリーチャーに変更しても"
             "よい）\n"
             "このクリーチャーが出た時、相手の手札を１枚見ないで"
             "選び、捨てさせる。\n"
             "各ターンの終わりに、このターン、相手が自身の手札を"
             "捨てていれば、自分のマナゾーンのカードを１枚、"
             "裏向きにしてもよい。（マナゾーンにある裏向きの"
             "カードは、マナの数字が１の無色カードとして扱う。"
             "その持ち主はそれをいつでも見てもよい）"),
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


def test_040_registered_form():
    d = find(CONV, "dm23ex3-040")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _face_down_mana(e, p=0):
    return [c for c in e.zlist("mana", p)
            if e.s.cards[c].controller == p
            and e.s.cards[c].face_down]


def _run_until_opp_charge(e, plays=(), may_yes=True):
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


def test_040_cip_discard_enables_turn_end_flip():
    """実カード: 出した時のハンデスで相手が手札を捨てたため、
    ターン終わりに自分のマナが１枚裏向きになる。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm23ex3-040", "T001", "T001"],
               "mana": ["T1445", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T001", "T001"], "shield": ["T001"] * 5})
    played = _run_until_opp_charge(e, plays=("dm23ex3-040",))
    assert played == ["dm23ex3-040"]
    assert len(_defns(e, "graveyard", 1)) == 1
    assert len(_face_down_mana(e)) == 1


def test_040_no_flip_without_opponent_discard():
    """実カード: 場に出た状態で始まり、相手が手札を捨てて
    いなければ、ターン終わりに裏向き化は起きない。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm23ex3-040"],
               "mana": ["T1445", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T001", "T001"], "shield": ["T001"] * 5})
    _run_until_opp_charge(e)
    assert _face_down_mana(e) == []
    assert "dm23ex3-040" in _defns(e, "bz", 0)
