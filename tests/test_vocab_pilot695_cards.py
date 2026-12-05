# -*- coding: utf-8 -*-
"""第695弾の実カード側: dmrp03-006《ジャババ・ハット》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（NEO進化
で出して攻撃すると自壊して場へ戻る／通常召喚では墓地に残る）。
実挙動テストは submit による登録後に通る（full_rules は
converted.yaml から読むため）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot695 import ATTACK_TRIGGER, RETURN_TRIGGER  # noqa: E402

FORM_001 = {
    "id": "dmrp03-006", "name": "ジャババ・ハット",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 5, "power": 7000, "mana": 1,
    "races": ["マフィ・ギャング"],
    "neo": True,
    "evolve_from": {"civs": ["darkness"]},
    "keywords": ["double_breaker"],
    "abilities": [copy.deepcopy(ATTACK_TRIGGER),
                  copy.deepcopy(RETURN_TRIGGER)],
    "text": ("NEO進化：自分の闇のクリーチャー１体の上に置いてもよい。"
             "（クリーチャーが下にあれば、これをNEO進化クリーチャー"
             "として扱う）W・ブレイカーこのクリーチャーが攻撃する時、"
             "攻撃の後、このクリーチャーを破壊する。このクリーチャー"
             "が墓地に置かれた時、それが墓地に置かれる直前に進化"
             "クリーチャーだったら、このカードをバトルゾーンに戻す。"),
    "source": {"official": "dmrp03-006", "review": "pending"},
}


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _generic(d, keys, e):
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "block" and "no_block" in keys:
        e.answer([keys.index("no_block")])
    elif d["kind"] == "choose_breaker":
        e.answer([max(range(len(keys)),
                  key=lambda i: int(keys[i].split(":")[1]))])
    elif d["kind"] == "choose_shields":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def test_pilot695_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(copy.deepcopy(FORM_001), load_tables()) is not None


def test_pilot695_cards_evolved_returns_to_battle_zone():
    """実カード: NEO進化で出して攻撃すると自壊して場へ戻る。
    下の T1661 は墓地に残る。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmrp03-006"], "mana": ["T1662"] * 5,
               "bz": ["T1661"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(120):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if "dmrp03-006" in _defns(e, "bz", 0) and "T1661" in _defns(e, "graveyard", 0):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:dmrp03-006:neo" in keys:
            e.answer([keys.index("play:dmrp03-006:neo")])
        elif kind == "attack" and "attack:dmrp03-006:player" in keys:
            e.answer([keys.index("attack:dmrp03-006:player")])
            attacked = True
        elif kind == "main" and d.get("player") == 1 and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "attack" and d.get("player") == 1 and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    assert attacked is True
    assert "dmrp03-006" in _defns(e, "bz", 0)
    assert "T1661" in _defns(e, "graveyard", 0)
