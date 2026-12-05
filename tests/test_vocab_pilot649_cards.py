"""第649弾 battle_opponent_reference の実カードテスト。
dmr01-049《アクア・カスケード》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot649.py）とは別 invocation
で実行すること。登録形は提出形と一致（単独印刷・alias なし）。

実挙動は T1574 型と同形で、実カードで次を確認する。
- 手札から召喚でき（水コスト2）、相手ターンに相手クリーチャー
  がプレイヤーを攻撃したところをブロックすると、バトルに負けた
  相手クリーチャーは破壊されず場に残り、シールドは減らない
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot649 import FORM_1574, _drive  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dmr01-049"

FORM_CARD = dict(FORM_1574, id=CARD)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot649_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert not d["source"].get("aliases")
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def test_pilot649_cards_summon_and_block(rules):
    """実カード: 手札から召喚し、相手ターンに相手クリーチャーの
    プレイヤー攻撃をブロックすると、負けた相手クリーチャーは
    破壊されず場に残り、シールドは減らない。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T1482"] * 2,
               "bz": [], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    played = {"done": False}

    # 召喚は _drive の main 分岐では拾えないため、専用の簡易駆動で
    # 召喚まで進め、その後 _drive に引き継ぐ。
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d["player"] == 0 and not played["done"]:
            if f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
                played["done"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if played["done"] and _in_zone(e, "bz", 0, CARD):
            break
    assert played["done"]
    assert _in_zone(e, "bz", 0, CARD)
    # 相手 T001 は相手ターン1に攻撃できるよう召喚酔いを外す。
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(
        e, attack_plan=((1, "T001", "player"),),
        stop=lambda e: e.s.turn >= 3
        and _in_zone(e, "bz", 1, "T001"),
        block_with=CARD)
    assert st["attacked"] == 1
    assert st["blocked"] == 1
    assert _in_zone(e, "bz", 1, "T001")  # 負けたが破壊されず残る
    assert _in_zone(e, "bz", 0, CARD)
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert len(e.zlist("shield", 0)) == 5
