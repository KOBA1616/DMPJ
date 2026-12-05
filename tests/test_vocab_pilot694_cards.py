# -*- coding: utf-8 -*-
"""第694弾の実カード側: dm23rp2x-021《バーチカル・ワイバーン》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（相手の
攻撃で delayed_trigger が発火し、相手が自身の最小パワー T1656 を
選んで破壊する）。実挙動テストは submit による登録後に通る
（full_rules は converted.yaml から読むため）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot694 import MIN_POWER_TRIGGER, STP_TRIGGER  # noqa: E402

FORM_001 = {
    "id": "dm23rp2x-021", "name": "バーチカル・ワイバーン",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 5000, "mana": 1,
    "races": ["アーマード・ワイバーン"],
    "keywords": ["s_trigger_plus"],
    "abilities": [copy.deepcopy(STP_TRIGGER),
                  copy.deepcopy(MIN_POWER_TRIGGER)],
    # partial に rule 処理済みの内容があるため merge_split が走り、
    # text は rejects 行の公式文に置き換えられる（第690弾の訂正記録を参照）。
    "text": ("{STP} S・トリガー・プラス（このクリーチャーを自分のシールドゾーンから"
             "手札に加える時、コストを支払わずにすぐ召喚してもよい。それが相手の"
             "ターンで、そのターン中に自分のシールドが２つ以上ブレイクされていれば、"
             "このクリーチャーに{x+}能力を与える）\n"
             "{x+}このクリーチャーが出た時、相手のパワー12000以下のクリーチャーを"
             "１体選び、破壊する。\n"
             "このクリーチャーが出た時、次の自分のターンのはじめまで、自分が攻撃"
             "される時、相手は自身のパワーが一番小さいクリーチャーを１体選び、"
             "破壊する。"),
    "source": {"official": "dm23rp2x-021", "review": "pending",
               "aliases": ["dm23rp2-021"]},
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


def test_pilot694_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(copy.deepcopy(FORM_001), load_tables()) is not None


def test_pilot694_cards_attacked_destroys_own_min_power():
    """実カード: 相手の攻撃で delayed_trigger が発火し、相手が自身の
    最小パワー T1656 を選んで破壊する。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm23rp2x-021"], "mana": ["T1659"] * 6,
               "shield": ["T001"] * 5},
              {"bz": ["T1656", "T1657", "T1658"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(120):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if "T1656" in _defns(e, "graveyard", 1):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:dm23rp2x-021" in keys:
            e.answer([keys.index("play:dm23rp2x-021")])
        elif kind == "main" and d.get("player") == 1 and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "attack" and "attack:T1658:player" in keys:
            e.answer([keys.index("attack:T1658:player")])
            attacked = True
        elif kind == "choose_cards":
            assert any("T1656" in k for k in keys), f"最小パワーの選択肢が無い: {keys}"
            e.answer([keys.index(next(k for k in keys if "T1656" in k))])
        else:
            _generic(d, keys, e)
    assert attacked is True
    assert "T1656" in _defns(e, "graveyard", 1)
    assert "T1657" in _defns(e, "bz", 1)
    assert "T1658" in _defns(e, "bz", 1)
    assert "dm23rp2x-021" in _defns(e, "bz", 0)
