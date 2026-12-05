# -*- coding: utf-8 -*-
"""第692弾の実カード側: dmrp04m-036《ドクターDr．》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（召喚時の
CIP で相手の奇数コスト・クリーチャーだけに deny が付く）。
実挙動テストは submit による登録後に通る（full_rules は
converted.yaml から読むため）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dmrp04m-036",
    "name": "ドクターDr．",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 3000, "mana": 1,
    "races": ["ジョーカーズ"],
    "keywords": ["s_trigger"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "cost_odd": True},
                         "count": "all"},
              "mod": {"deny": ["attack_player", "attack_creature",
                               "block"]},
              "duration": "end_of_turn"},
         ]},
    ],
    # merge_split が走るため text は rejects 行の公式文そのまま。
    "text": ("S・トリガー（このクリーチャーをシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ召喚してもよい）\n"
             "このクリーチャーがバトルゾーンに出た時、そのターン、相手のコストが"
             "奇数のクリーチャーは、攻撃もブロックもできない。"),
    "source": {"official": "dmrp04m-036", "review": "pending"},
}


def _bz_cid(e, defn, player=1):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def test_pilot692_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(copy.deepcopy(FORM_001), load_tables()) is not None


def test_pilot692_cards_cip_denies_odd_cost_only():
    """実カード: 召喚時の CIP で相手の奇数コスト・クリーチャーだけに
    deny [attack_player, attack_creature, block] が付く。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmrp04m-036", "T1644"], "mana": ["T1643"] * 10,
               "shield": ["T001"] * 5},
              {"bz": ["T1643", "T1644"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    odd = _bz_cid(e, "T1643")
    even = _bz_cid(e, "T1644")
    seen = False
    for _ in range(60):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        deny = e.chars_ro(odd).get("deny", [])
        if ("attack_player" in deny and "attack_creature" in deny
                and "block" in deny):
            seen = True
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:dmrp04m-036" in keys:
            e.answer([keys.index("play:dmrp04m-036")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert seen, "CIP の deny が奇数クリーチャーに付かなかった"
    assert "dmrp04m-036" in [e.s.cards[c].defn for c in e.zlist("bz", 0)]
    even_deny = e.chars_ro(even).get("deny", [])
    assert "attack_player" not in even_deny
    assert "attack_creature" not in even_deny
    assert "block" not in even_deny
