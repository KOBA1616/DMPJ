"""語彙パイロット第557弾の実カード parse テスト（ラウンド591で登録）。

reveal_count_draw 家族:
- dm29-010 氷牙バブル・ヘルマー公: 出た時、自分の手札から好きな枚数の
  呪文を見せてもよく、見せた呪文1枚につき各プレイヤーはカードを
  1枚引いてもよい（choose reveal＋as 束縛＋{var} ドロー＋may/opp_may）。
実挙動は proto の呪文役（T006）で固定する。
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

FORM_010 = {
    "id": "dm29-010", "name": "氷牙バブル・ヘルマー公",
    "types": ["creature"], "civs": ["water"], "cost": 5,
    "power": 4000, "races": ["サイバー・ウイルス", "ナイト"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"types": ["spell"]},
                             "count": "any"},
                  "reveal": True, "as": "shown"},
                 {"op": "may", "body": [
                     {"op": "draw", "count": {"var": "shown"}}]},
                 {"op": "opp_may", "body": [
                     {"op": "draw", "count": {"var": "shown"}}]}]}]},
    ],
    "text": ("このクリーチャーをバトルゾーンに出した時、自分の手札から"
             "好きな枚数の呪文を見せてもよい。見せた呪文１枚につき"
             "カードを１枚、各プレイヤーは引いてもよい。"),
}


def test_010_parse_and_skeleton():
    d = find(CONV, "dm29-010")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_010
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def test_010_reveal_two_both_draw():
    """実カード: 呪文2枚を見せると自分も相手も2枚引く。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"hand": ["dm29-010", "T006", "T006", "T006", "T001"],
               "mana": ["dm29-010", "T001", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
        "p1": {"hand": ["T001", "T001"], "shield": ["T001"] * 5},
        "seed": 591})
    players = []
    shown = 0
    entered = False
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if any(e.s.cards[c].defn == "dm29-010" for c in e.zlist("bz", 0)):
            entered = True
        if d["kind"] == "main" and "play:dm29-010" in keys:
            e.answer([keys.index("play:dm29-010")])
        elif d["kind"] == "yes_no" and entered:
            players.append(d["player"])
            e.answer([keys.index("yes")])
        elif d["kind"] == "choose_cards" and entered:
            idxs = [i for i, o in enumerate(d["options"])
                    if o.get("cid") is not None
                    and e.s.cards[o["cid"]].defn == "T006"
                    and e.s.cards[o["cid"]].zone == "hand"]
            assert len(idxs) == 3
            shown = 2
            e.answer(idxs[:2])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if len(players) == 3:
            break
    assert entered
    assert players == [0, 0, 1]
    assert shown == 2
    # トリガー解決直後の最初の決定まで進めて照合する
    # （相手分はターン開始ドロー1枚を含む）
    for _ in range(60):
        if e.advance() is not None:
            break
    assert len(e.zlist("hand", 0)) == 6
    assert _defns(e, "hand", 0)["T006"] == 3   # 見せた呪文は手札に残る
    assert len(e.zlist("deck", 0)) == 18
    assert len(e.zlist("hand", 1)) == 5
    assert len(e.zlist("deck", 1)) == 17
