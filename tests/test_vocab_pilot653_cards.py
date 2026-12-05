"""第653弾 battle_loser_not_destroyed_vs_self の実カードテスト。
dm20-025《封魔ボルティス》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot653.py）とは別 invocation
で実行すること。登録形は提出形と一致する見込み（単独印刷・
alias なし。text は公式生テキストと同一）。

実挙動は T1578 型と同形で、実カードで次を確認する。
- 相手 T001 の攻撃を実カードでブロックすると、T001 は負けても
  破壊されず場に留まる
- 相手 T142 の攻撃をブロックすると、実カードが負けて墓地へ行く
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot653 import FORM_1578  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm20-025"

FORM_CARD = dict(FORM_1578, id=CARD)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot653_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert not d["source"].get("aliases")
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _in_bz(e, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.bz_tops(p))


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def _drive_cards(rules, attacker):
    """相手ターンの攻撃でバトルを作る。自分のターン1は main・attack
    とも pass。相手は attacker でプレイヤーへ攻撃し、実カードで
    ブロックする。turn >= 3 まで進めて返す。"""
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5},
              {"bz": [attacker], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"attacked": 0, "blocked": False}
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 1:
            want = f"attack:{attacker}:player"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and d.get("player") == 0:
            idx = next(i for i, k in enumerate(keys) if CARD in k)
            e.answer([idx])
            state["blocked"] = True
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn >= 3:
            break
    return e, state


def test_pilot653_cards_block_loser_stays(rules):
    """実カード: T001 が負けても破壊されず場に留まる。"""
    e, st = _drive_cards(rules, "T001")
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_bz(e, 1, "T001")
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert _in_bz(e, 0, CARD)
    assert len(e.zlist("shield", 0)) == 5


def test_pilot653_cards_block_loser_self_dies(rules):
    """実カード対照: T142 に負けると実カードが墓地へ行く。"""
    e, st = _drive_cards(rules, "T142")
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_zone(e, "graveyard", 0, CARD)
    assert _in_bz(e, 1, "T142")
