"""第652弾 blocker_dies_after_battle_even_if_wins の実カードテスト。
dm01-028《ブラック・スレイヤー》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot652.py）とは別 invocation
で実行すること。登録形は提出形と一致する見込み（単独印刷・
alias なし。text は公式生テキストと同一）。

実挙動は T1577 型と同形で、実カードで次を確認する。
- 手札から唱え（闇コスト1）、T001 で攻撃して相手 T004 に
  ブロックされると、T004 はバトルに勝っても墓地へ行く
- 唱えなければ T004 は勝って場に残る
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot652 import FORM_1577  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm01-028"

FORM_CARD = dict(FORM_1577, id=CARD)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot652_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert not d["source"].get("aliases")
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def _in_bz(e, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.bz_tops(p))


def _drive_cards(rules, cast_spell, block_with):
    """実カードを唱えてから（cast_spell が False なら唱えない）T001 で
    プレイヤーへ攻撃する。block_with が "T004" なら相手は T004 で
    ブロックし、"no_block" ならブロックしない。"""
    e = setup(rules,
              {"hand": [CARD] if cast_spell else [],
               "mana": ["T1445"],
               "bz": ["T001"], "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"cast": False, "attacked": 0, "blocked": False}
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0:
            if f"play:{CARD}" in keys and not state["cast"]:
                e.answer([keys.index(f"play:{CARD}")])
                state["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d.get("player") == 0:
            if "attack:T001:player" in keys:
                e.answer([keys.index("attack:T001:player")])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and d.get("player") == 1:
            if block_with == "T004":
                idx = next(i for i, k in enumerate(keys) if "T004" in k)
                e.answer([idx])
                state["blocked"] = True
            else:
                e.answer([keys.index("no_block")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 0, "T001"):
            break
        if len(e.zlist("shield", 1)) < 5:
            break
    return e, state


def test_pilot652_cards_block_win_destroyed(rules):
    """実カード: 唱えてブロック → T004 は勝っても墓地へ。"""
    e, st = _drive_cards(rules, True, "T004")
    assert st["cast"]
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_zone(e, "graveyard", 1, "T004")
    assert _in_zone(e, "graveyard", 0, "T001")
    assert len(e.zlist("shield", 1)) == 5


def test_pilot652_cards_no_spell_blocker_survives(rules):
    """実カード対照（唱えない）: T004 は勝って場に残る。"""
    e, st = _drive_cards(rules, False, "T004")
    assert not st["cast"]
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_bz(e, 1, "T004")
    assert _in_zone(e, "graveyard", 0, "T001")
