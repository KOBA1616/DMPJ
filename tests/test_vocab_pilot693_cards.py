# -*- coding: utf-8 -*-
"""第693弾の実カード側: dmx21-021《ゴッド・オブ・ゼット》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（唱えて
3神のうち2体を選び bz に出す）。実挙動テストは submit による登録
後に通る（full_rules は converted.yaml から読むため）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

NAME_FILTER = {"types": ["creature"],
               "any_of": [{"name": "龍神ヘヴィ"},
                          {"name": "龍神メタル"},
                          {"name": "破壊神デス"}]}

FORM_001 = {
    "id": "dmx21-021", "name": "ゴッド・オブ・ゼット",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 8, "mana": 1,
    "spell": [
        {"op": "choose",
         "select": {"zone": "hand", "owner": "you",
                    "filter": copy.deepcopy(NAME_FILTER),
                    "count": 2, "up_to": True},
         "as": "chosen"},
        {"op": "move",
         "select": {"ref": "chosen", "count": "all"},
         "to": "bz", "reason": "put"},
    ],
    # partial に rule 処理済みの内容が無いため merge_split は走らず、
    # 提出した text がそのまま登録される（第690弾の訂正記録を参照）。
    "text": ("名前に《龍神ヘヴィ》《龍神メタル》または《破壊神デス》を持つ"
             "クリーチャーを２体まで、自分の手札からバトルゾーンに出す。"),
    "source": {"official": "dmx21-021", "review": "pending"},
}


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def test_pilot693_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(copy.deepcopy(FORM_001), load_tables()) is not None


def test_pilot693_cards_cast_puts_two_named():
    """実カード: 唱えて3神のうち2体を選び bz に出す。残りは手札に残る。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmx21-021", "T1646", "T1647", "T1648", "T1649"],
               "mana": ["T1646"] * 8, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    picked = False
    for _ in range(60):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if "T1646" in _defns(e, "bz", 0) and "T1647" in _defns(e, "bz", 0):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:dmx21-021" in keys:
            e.answer([keys.index("play:dmx21-021")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "choose_cards" and not picked:
            idx = [i for i, k in enumerate(keys)
                   if k.startswith("hand:T1646:") or k.startswith("hand:T1647:")]
            assert idx, f"選べる対象が無い: {keys}"
            e.answer(idx)
            picked = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert "T1646" in _defns(e, "bz", 0)
    assert "T1647" in _defns(e, "bz", 0)
    assert "T1648" in _defns(e, "hand", 0)
    assert "T1649" in _defns(e, "hand", 0)
    assert "dmx21-021" in _defns(e, "graveyard", 0)
