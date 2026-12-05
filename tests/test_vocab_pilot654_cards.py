"""第654弾 being_attacked_power の実カードテスト。
dm39-036《涅槃の守護者パドゥマ》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot654.py）とは別 invocation
で実行すること。登録形は提出形と一致する見込み（単独印刷・
alias なし。text は公式生テキストと同一）。

実挙動は T1579 型と同形で、実カードで次を確認する。
- 相手 T1544（3000）がタップした実カードを攻撃すると、実カードは
  6500 になって勝ち、T1544 は墓地へ行く
- 実カードが攻撃中は +4000 が付かず、T1544 に負ける
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot654 import FORM_1579  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm39-036"

FORM_CARD = dict(FORM_1579, id=CARD)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot654_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert not d["source"].get("aliases")
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_bz(e, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.bz_tops(p))


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def test_pilot654_cards_attacked_bonus_wins(rules):
    """実カード: 攻撃されている間 +4000 で T1544 に勝つ。"""
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5},
              {"bz": ["T1544"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    tapped_late = False
    attacked = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if not tapped_late and d.get("player") == 1 and e.s.turn >= 2:
            e.s.cards[_bz_cid(e, 0, CARD)].tapped = True
            tapped_late = True
        if kind == "attack" and d.get("player") == 1:
            want = f"attack:T1544:{CARD}"
            if want in keys:
                e.answer([keys.index(want)])
                attacked += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 1, "T1544"):
            break
    assert tapped_late
    assert attacked == 1
    assert _in_zone(e, "graveyard", 1, "T1544")
    assert _in_bz(e, 0, CARD)


def test_pilot654_cards_attacking_no_bonus(rules):
    """実カード対照（攻撃中は付かない）: 実カードが T1544 を攻撃して
    負ける。"""
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5},
              {"bz": ["T1544"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e.s.cards[_bz_cid(e, 1, "T1544")].tapped = True
    attacked = 0
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            want = f"attack:{CARD}:T1544"
            if want in keys:
                e.answer([keys.index(want)])
                attacked += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 0, CARD):
            break
    assert attacked == 1
    assert _in_zone(e, "graveyard", 0, CARD)
    assert _in_bz(e, 1, "T1544")
