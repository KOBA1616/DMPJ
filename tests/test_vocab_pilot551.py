"""語彙パイロット第551弾: leave_trigger（相手のクリーチャーがバトルゾーンを
離れた時の誘発）。

新規語彙は足さない: 「離れた時」は when {event: move, from: bz} で表せる
（_match_when は bz 内移動を「離れた」から除外する第183弾の処理を持つ）。
相手のクリーチャーに絞るのは subject {owner: opp, filter}、「自分の
ターン中に」は if {is_turn: you}。効果側は第548弾の確立形
（choose look で上3枚を pile に束縛→filter＋count: any の move で
好きな数を手札へ→残りを移動）を、残りの行き先を墓地に変えて使う。
- T1456 ヤミノ型: dm37-045 ヤミノドーベルと同形（ブロッカー＋
  攻撃できない＋離脱誘発）。
- T1457 試験用Zビースト: 名前に「Z」を含むクリーチャー役。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1456 = ("ブロッカー\nこのクリーチャーは、攻撃することができない。\n"
             "自分のターン中に相手のクリーチャーがバトルゾーンを離れた時、"
             "自分の山札の上から３枚をすべてのプレイヤーに見せてもよい。"
             "そうした場合、その中から、名前に「Z」とあるクリーチャーを"
             "好きな数自分の手札に加え、その後、残りを自分の墓地に置く。")

FORM_1456 = {
    "id": "T1456", "name": "T1456 ヤミノ型",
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
    "text": TEXT_1456,
}

FORM_1457 = {
    "id": "T1457", "name": "試験用Zビースト",
    "types": ["creature"], "civs": ["nature"], "cost": 2,
    "power": 1000, "races": ["テスト"], "mana": 1, "text": "",
}


def test_pilot551_parse_and_skeleton():
    for form in (FORM_1456, FORM_1457):
        d = find(PROTO, form["id"])
        assert {k: v for k, v in d.items() if k != "source"} == form
        parse_card(d, TABLES)


def _fix_top3(e):
    """山札の上3枚を [Z, 非Z, Z] に固定する（上＝先頭）。"""
    z = e.s.zones["deck"][0]
    by = {}
    for c in z:
        by.setdefault(e.s.cards[c].defn, []).append(c)
    top = [by["T1457"][0], by["T001"][0], by["T1457"][1]]
    e.s.zones["deck"][0][:] = top + [c for c in z if c not in top]
    return top


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _setup_stage(rules):
    e = setup(rules, {"bz": ["T1456"], "hand": ["T006"],
                      "mana": ["T005", "T001", "T001"],
                      "deck": ["T1457", "T1457", "T001"] + ["T001"] * 10,
                      "shield": ["T001"]},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    _fix_top3(e)
    return e


def test_pilot551_leave_trigger_fires(rules):
    """自分のターンに相手クリーチャーが離れると誘発し、見た3枚から
    Zクリーチャーを好きな数（ここでは1枚だけ）手札に加え、残りは墓地へ。"""
    e = _setup_stage(rules)
    deck_n0 = len(e.zlist("deck", 0))
    state = {"may": 0, "picked": None}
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
            e.answer([idx])                      # T006 の破壊対象
        elif d["kind"] == "yes_no":
            state["may"] += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "choose_cards" and any(
                o.get("cid") is not None
                and e.s.cards[o["cid"]].defn == "T1457"
                for o in d["options"]):
            idx = next(i for i, o in enumerate(d["options"])
                       if o.get("cid") is not None
                       and e.s.cards[o["cid"]].defn == "T1457")
            state["picked"] = d["options"][idx]["cid"]
            e.answer([idx])                      # Z は1枚だけ取る
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    # 効果の残り（残りを墓地へ）が解決するまで進める
    for _ in range(60):
        gy0 = _defns(e, "graveyard", 0)
        if gy0.get("T1457", 0) >= 1 and gy0.get("T001", 0) >= 1:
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
    assert state["picked"] is not None
    assert _defns(e, "hand", 0)["T1457"] == 1          # 取ったのは1枚だけ
    gy = _defns(e, "graveyard", 0)
    assert gy["T1457"] == 1                            # 取らなかった Z は墓地
    assert gy["T001"] == 1                             # 見た3枚の非Z分
    assert gy["T006"] == 1                             # 唱えた呪文自身
    assert _defns(e, "graveyard", 1)["T001"] == 1      # 破壊分は相手の墓地へ
    assert len(e.zlist("deck", 0)) == deck_n0 - 3      # 上3枚は消費された


def test_pilot551_leave_trigger_decline(rules):
    """may を断れば山札はそのまま（3枚は山札の上に戻る）。"""
    e = _setup_stage(rules)
    deck0 = list(e.zlist("deck", 0))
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
            e.answer([keys.index("no")])
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert state["may"] == 1
    assert list(e.zlist("deck", 0)) == deck0
    assert _defns(e, "hand", 0)["T1457"] == 0


def test_pilot551_no_fire_on_opponent_turn(rules):
    """相手のターンに相手クリーチャーが離れても誘発しない（is_turn: you）。"""
    e = setup(rules, {"bz": ["T1456", "T004"],
                      "deck": ["T1457", "T1457", "T001"] + ["T001"] * 10,
                      "shield": ["T001"]},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    deck0 = len(e.zlist("deck", 0))
    yes_no = 0
    blocked = False
    for _ in range(400):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            yes_no += 1
            e.answer([keys.index("no")])
        elif d["kind"] == "attack" and "attack:T001:player" in keys:
            e.answer([keys.index("attack:T001:player")])
        elif d["kind"] == "block":
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == "T004"), None)
            if idx is not None:
                e.answer([idx])                  # T004 でブロック→T001 破壊
                blocked = True
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if blocked and d["kind"] == "charge" and d["player"] == 0:
            break
    assert blocked
    assert _defns(e, "graveyard", 1)["T001"] == 1   # 相手クリーチャーは離れた
    assert yes_no == 0                              # しかし誘発の諮問は無い
    # 山札は自分の第2ターンの開始ドローで1枚だけ減る（誘発では減らない）
    assert len(e.zlist("deck", 0)) == deck0 - 1
    assert _defns(e, "hand", 0)["T1457"] == 0
