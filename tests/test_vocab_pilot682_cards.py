# -*- coding: utf-8 -*-
"""第682弾の実カード側: dm26sd1-w010《龍装者 バルチュリス》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（2度目の
攻撃の終わりに手札から出る）。同名別刷り13件は source.aliases に畳み込み。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dm26sd1-w010", "name": "龍装者 バルチュリス",
    "types": ["creature"], "civs": ["fire"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["ドラゴンギルド", "ビートジョッキー"],
    "text": ("自分のクリーチャーが攻撃する時、このクリーチャーが自分の手札にあり、"
             "それがこのターン２度目の攻撃であれば、攻撃の後、このターン自分の"
             "《龍装者 バルチュリス》が出ていなければ、このクリーチャーを出してもよい。\n"
             "スピードアタッカー（このクリーチャーは召喚酔いしない）"),
    "keywords": ["speed_attacker"],
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "attack_end",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "if": {"all": [
             {"cmp": [{"turn_count": {"kind": "attack"}}, "==", 2]},
             {"cmp": [{"entered": {"owner": "you",
                                   "filter": {"name_has": "龍装者 バルチュリス"}}},
                      "==", 0]},
         ]},
         "effect": [
             {"op": "may",
              "body": [{"op": "move",
                        "select": {"ref": "self", "count": 1},
                        "to": "bz", "reason": "put"}]},
         ]},
    ],
    "source": {"official": "dm26sd1-w010", "review": "pending",
               "aliases": ["dm23bd2-012", "dm23ex2-077", "dm24bd1-018",
                           "dm24ex4-072", "dm24ex4-pr032", "dm24rp4-sp5",
                           "dmbd15-017", "dmbd19-014", "dmex06-083",
                           "dmrp05-049", "promoy17-079", "promoy19-028",
                           "promoy19-031"]},
}


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _drive(e, stop, attacks=(), limit=800):
    attacked = 0
    attacks = list(attacks)
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and e.s.active == 0 and attacked < len(attacks):
            prefix = f"attack:{attacks[attacked]}:"
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith(prefix)), None)
            if hit is not None:
                e.answer([hit])
                attacked += 1
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot682_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot682_cards_second_attack_puts_out():
    rules = full_rules()
    e = setup(rules, {"bz": ["T001", "T004"], "hand": ["dm26sd1-w010"]},
              {}, filler="T003")
    _drive(e, lambda e: _in_zone(e, "bz", 0, "dm26sd1-w010"),
           attacks=("T001", "T004"))
    assert _in_zone(e, "bz", 0, "dm26sd1-w010")
    assert not _in_zone(e, "hand", 0, "dm26sd1-w010")
