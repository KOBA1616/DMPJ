"""語彙パイロット第585弾の実カード parse テスト（ラウンド619で登録）。

same_cost_bounce 家族:
- dm26sd1-q003 五番龍 レイクポーチャー ParZero: 出た時、
  山札の上から６枚を見て２枚を手札に加え、残りを好きな
  順序で山札の下に置く。その後、手札を１枚表向きにして
  もよい。そうしたら、その表向きにしたカードと同じ
  コストの相手のクリーチャーを１体選び、手札に戻す。
  「同じコスト」はフィルタの cost_le / cost_ge に
  {cost_of: shown} を同値で対に書く形。
実挙動は踏み台の proto（T001 / T068 / T142）で固定する。
登録形の text は partial の原文（公式全文）がそのまま
残った形。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_EQ_SHOWN = {"cost_of": "shown"}

FORM = {
    "id": "dm26sd1-q003", "name": "五番龍 レイクポーチャー ParZero",
    "types": ["creature"], "civs": ["water"], "cost": 5,
    "power": 8000, "races": ["ジャイアント・ドラゴン"],
    "mana": 1, "keywords": ["blocker", "double_breaker"],
    "text": ("ブロッカー（このクリーチャーをタップして、相手"
             "クリーチャーの攻撃先をこのクリーチャーに変更して"
             "もよい）\n"
             "ジャストダイバー（このクリーチャーが出た時、次の"
             "自分のターンのはじめまで、このクリーチャーは相手に"
             "選ばれず、攻撃されない）\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "このクリーチャーが出た時、自分の山札の上から"
             "６枚を見る。その中から２枚を手札に加え、残りを"
             "好きな順序で山札の下に置く。その後、自分の手札を"
             "１枚表向きにしてもよい。そうしたら、その表向きに"
             "したカードと同じコストの相手のクリーチャーを"
             "１体選び、持ち主の手札に戻す。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"deny": ["be_chosen", "be_attacked"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 6, "look": True, "count": "all"},
              "as": "pile"},
             {"op": "move",
              "select": {"ref": "pile", "count": 2},
              "to": "hand", "reason": "draw"},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "deck", "reason": "put",
              "position": "bottom", "order": "choose"},
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "hand", "owner": "you",
                             "count": 1},
                  "reveal": True, "as": "shown"},
                 {"op": "choose",
                  "select": {"zone": "bz", "owner": "opp",
                             "filter": {"types": ["creature"],
                                        "cost_le": _EQ_SHOWN,
                                        "cost_ge": _EQ_SHOWN},
                             "count": 1},
                  "as": "tgt"},
                 {"op": "move",
                  "select": {"ref": "tgt"},
                  "to": "hand", "reason": "return"}]}]}],
}


def test_q003_registered_form():
    d = find(CONV, "dm26sd1-q003")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_q003_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm26sd1-q003" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_q003_bounce_same_cost():
    """実カード: コスト3の T068 を公開すると、同じコスト3の
    相手の T068 だけが手札に戻る。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm26sd1-q003", "T068"],
               "mana": ["dm26sd1-q003", "T001", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068", "T142"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:dm26sd1-q003" in keys:
            e.answer([keys.index("play:dm26sd1-q003")])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif d["kind"] == "choose_cards":
            hand_opts = [i for i, o in enumerate(d["options"])
                         if o.get("cid") is not None
                         and e.s.cards[o["cid"]].zone == "hand"
                         and e.s.cards[o["cid"]].controller == 0]
            if hand_opts:
                pick = next(i for i in hand_opts
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == "T068")
                e.answer([pick])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert _defns(e, "bz", 1) == ["T142"]
    assert _defns(e, "hand", 1) == ["T001", "T068"]
    assert _defns(e, "hand", 0) == ["T001", "T001", "T068"]
