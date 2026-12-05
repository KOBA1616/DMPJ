"""語彙パイロット第551弾の実カード parse テスト（ラウンド585で登録）。

leave_trigger 家族:
- dm37-045 ヤミノドーベル: ブロッカー＋攻撃できない＋自分のターン中に
  相手のクリーチャーがバトルゾーンを離れた時の誘発（上3枚を見て、
  名前に「Z」とあるクリーチャーを好きな数手札に加え、残りを墓地へ）。
実挙動は proto の役（T006 破壊呪文、T1457 Zクリーチャー）で固定する。
"""
import os
from collections import Counter
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_045 = {
    "id": "dm37-045", "name": "ヤミノドーベル",
    "types": ["creature"], "civs": ["darkness"], "cost": 3,
    "power": 2000, "races": ["ダーク・モンスター"],
    "mana": 1, "keywords": ["blocker", "cannot_attack"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "if": {"is_turn": "you"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "deck", "owner": "you", "from_top": 3,
                             "look": True, "count": "all"},
                  "as": "pile"},
                 {"op": "move",
                  "select": {"ref": "pile",
                             "filter": {"types": ["creature"],
                                        "name_has": "Z"},
                             "count": "any"},
                  "to": "hand", "reason": "draw"},
                 {"op": "move",
                  "select": {"ref": "pile", "count": "all"},
                  "to": "graveyard", "reason": "put"}]}]},
    ],
    "text": ("ブロッカー\n"
             "このクリーチャーは、攻撃することができない。\n"
             "自分のターン中に相手のクリーチャーがバトルゾーンを離れた時、"
             "自分の山札の上から３枚をすべてのプレイヤーに見せてもよい。"
             "そうした場合、その中から、名前に「Z」とあるクリーチャーを"
             "好きな数自分の手札に加え、その後、残りを自分の墓地に置く。"),
}


def test_045_parse_and_skeleton():
    d = find(CONV, "dm37-045")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_045
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def test_045_real_card_leave_trigger():
    """実カード: 自分のターンに相手クリーチャーを破壊すると誘発し、
    上3枚から Z を好きな数（ここでは全て）手札に加え、残りは墓地へ。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["dm37-045"], "hand": ["T006"],
               "mana": ["T005", "T001", "T001"],
               "deck": ["T1457", "T1457", "T001"] + ["T001"] * 10,
               "shield": ["T001"]},
        "p1": {"bz": ["T001"], "shield": ["T001"] * 5},
        "seed": 585})
    z = e.s.zones["deck"][0]
    by = {}
    for c in z:
        by.setdefault(e.s.cards[c].defn, []).append(c)
    top = [by["T1457"][0], by["T001"][0], by["T1457"][1]]
    e.s.zones["deck"][0][:] = top + [c for c in z if c not in top]
    deck_n0 = len(z)
    state = {"may": 0}
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T006" in keys:
            e.answer([keys.index("play:T006")])
        elif d["kind"] == "choose_cards" and any(
                o.get("cid") is not None
                and e.s.cards[o["cid"]].controller == 1
                and e.s.cards[o["cid"]].zone == "bz"
                for o in d["options"]):
            idx = next(i for i, o in enumerate(d["options"])
                       if o.get("cid") is not None
                       and e.s.cards[o["cid"]].controller == 1)
            e.answer([idx])
        elif d["kind"] == "yes_no":
            state["may"] += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "choose_cards" and any(
                o.get("cid") is not None
                and e.s.cards[o["cid"]].defn == "T1457"
                for o in d["options"]):
            idxs = [i for i, o in enumerate(d["options"])
                    if o.get("cid") is not None
                    and e.s.cards[o["cid"]].defn == "T1457"]
            e.answer(idxs)                       # Z は2枚とも取る
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    for _ in range(60):
        if _defns(e, "graveyard", 0).get("T001", 0) >= 1:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert state["may"] == 1
    assert _defns(e, "hand", 0)["T1457"] == 2
    gy = _defns(e, "graveyard", 0)
    assert gy["T001"] == 1 and gy["T006"] == 1
    assert _defns(e, "graveyard", 1)["T001"] == 1
    assert len(e.zlist("deck", 0)) == deck_n0 - 3
