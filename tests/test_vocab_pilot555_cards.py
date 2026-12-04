"""語彙パイロット第555弾の実カード parse テスト（ラウンド589で登録）。

attack_count_this_turn_condition 家族:
- dm25ex3-014 《轟速 ジャッカー》: 出た時の mill（partial の確立形。
  partial は同一誘発が重複していたため登録形では1つに整理）＋
  「自分のターンの終わりに、このターン、クリーチャーが２回以上
  攻撃していれば、このクリーチャーを自分の墓地からタップして
  出してもよい」（zone: graveyard 誘発＋ turn_count {kind: attack,
  owner: you} >= 2 ＋ may move reason: put, tapped: true）＋
  超魂X のスレイヤー付与（partial の確立形）。
実挙動は proto の攻撃役（T005/T007）で固定する。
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

FORM_014 = {
    "id": "dm25ex3-014",
    "name": "轟速 ジャッカー",
    "types": ["creature"], "civs": ["darkness"], "cost": 2, "power": 1000,
    "races": ["ヒューマノイド", "フュージョナー"], "mana": 1,
    "keywords": ["slayer"],
    "text": ("このクリーチャーが出た時、自分の山札の上から１枚を墓地に置く。\n"
             "自分のターンの終わりに、このターン、クリーチャーが２回以上攻撃していれば、このクリーチャーを自分の墓地からタップして出してもよい。\n"
             "超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\n"
             "スレイヤー（このクリーチャーがバトルする時、バトルの後、相手クリーチャーを破壊する）"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "mill", "owner": "you", "count": 1}]},
        {"kind": "trigger", "zone": "graveyard",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"cmp": [{"turn_count": {"kind": "attack", "owner": "you"}},
                        ">=", 2]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move", "select": {"ref": "self"},
                   "to": "bz", "reason": "put", "tapped": True}]}]},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["slayer"]}, "choukon": True}],
}


def test_014_parse_and_skeleton():
    d = find(CONV, "dm25ex3-014")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_014
    parse_card(d, TABLES)


def test_014_real_card_two_attacks_revives_tapped():
    """実カード: 墓地にある実カードが、2回攻撃したターンの終わりに
    may で提示され、了承するとタップして場に出る。"""
    e = scenario.build(full_rules(), {
        "p0": {"bz": ["T005", "T007"], "graveyard": ["dm25ex3-014"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": 589})
    want = ["attack:T005:player", "attack:T007:player"]
    may_log = []
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack":
            nxt = next((k for k in want if k in keys), None)
            if nxt is not None:
                e.answer([keys.index(nxt)])
                want.remove(nxt)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            may_log.append(d)
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert len(may_log) == 1
    defns = Counter(e.s.cards[c].defn for c in e.zlist("bz", 0))
    assert defns.get("dm25ex3-014", 0) == 1
    card = next(c for c in e.s.cards
                if c.defn == "dm25ex3-014" and c.zone == "bz")
    assert card.tapped is True
    # 出た時: 山札の上1枚が墓地へ
    grave = Counter(e.s.cards[c].defn for c in e.zlist("graveyard", 0))
    assert grave.get("T001", 0) == 1
