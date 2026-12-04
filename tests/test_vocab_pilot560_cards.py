"""語彙パイロット第560弾の実カード parse テスト（ラウンド594で登録）。

reveal_count_effect 家族:
- dm32-025 死神獣ヤミノゼキア: CIP「自分の手札にある進化クリーチャーを
  好きな数見せる。見せたクリーチャー１体につき、相手のクリーチャーを
  １体選び、ターンの終わりまでパワーを-2000する。同じクリーチャーを
  ２回以上選んでもよい」（choose reveal ＋ repeat over ＋ modify）。
実挙動は proto の踏み台役（T1473 進化役・T017 相手役・T001）で固定する。
パワーの照合は CIP 解決直後の自分の攻撃決定の時点で行う
（end_of_turn の mod はターン終了で消えるため）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_025 = {
    "id": "dm32-025", "name": "死神獣ヤミノゼキア",
    "types": ["creature"], "civs": ["darkness"], "cost": 5,
    "power": 3000, "races": ["ダーク・モンスター"],
    "mana": 1, "keywords": ["blocker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "evolution": True},
                         "count": "any"},
              "reveal": True, "as": "shown"},
             {"op": "repeat", "over": "shown", "body": [
                 {"op": "modify",
                  "select": {"zone": "bz", "owner": "opp",
                             "filter": {"types": ["creature"]},
                             "count": 1},
                  "mod": {"power": -2000},
                  "duration": "end_of_turn"}]}]}],
    "text": ("ブロッカー\n"
             "このクリーチャーをバトルゾーンに出した時、自分の手札にある"
             "進化クリーチャーを好きな数見せる。こうして見せたクリーチャー"
             "１体につき、相手のクリーチャーを１体バトルゾーンから選ぶ。"
             "選んだ相手クリーチャーのパワーは、ターンの終わりまで"
             "-2000される。同じクリーチャーを２回以上選んでもよい。"),
}


def test_025_parse_and_skeleton():
    d = find(CONV, "dm32-025")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_025
    parse_card(d, TABLES)


def test_025_reveal_two_same_target():
    """実カード: 進化2枚を見せ、同じ相手を2回選ぶとパワー 6000→2000。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T001"],
               "hand": ["dm32-025", "T1473", "T1473", "T1473", "T001"],
               "mana": ["dm32-025"] * 5,
               "shield": ["T001"] * 5},
        "p1": {"bz": ["T017", "T017"], "shield": ["T001"] * 5},
        "seed": 594})
    targets = e.bz_tops(1)
    assert len(targets) == 2
    played = False
    picks = 0
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if played and picks == 2 and d["kind"] == "attack" \
                and d["player"] == 0:
            break
        if not played and d["kind"] == "main" \
                and "play:dm32-025" in keys:
            e.answer([keys.index("play:dm32-025")])
            played = True
        elif d["kind"] == "choose_cards":
            hand_idx = [i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].zone == "hand"]
            if hand_idx:
                evo = [i for i in hand_idx
                       if e.s.cards[d["options"][i]["cid"]].defn
                       == "T1473"]
                assert len(evo) == 3
                e.answer(evo[:2])
                continue
            bz_idx = [i for i, o in enumerate(d["options"])
                      if o.get("cid") is not None
                      and e.s.cards[o["cid"]].zone == "bz"
                      and e.s.cards[o["cid"]].controller == 1]
            if bz_idx:
                pick = next(i for i in bz_idx
                            if d["options"][i]["cid"] == targets[0])
                e.answer([pick])
                picks += 1
                continue
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played and picks == 2
    assert e.chars(targets[0])["power"] == 2000
    assert e.chars(targets[1])["power"] == 6000
