"""第650弾 destroy_after_battle の実カードテスト。
dm07-003《戦艦男》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot650.py）とは別 invocation
で実行すること。登録形は提出形と一致（単独印刷・alias なし）。

実挙動は T1575 型と同形で、実カードで次を確認する。
- 手札から召喚でき（闇コスト6）、自分のターン2に起動してから、
  闇の T1445 がタップした相手 T004 を攻撃して勝つと、T004 は
  墓地へ行き、勝った T1445 もバトルの後に墓地へ行く
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot650 import FORM_1575, _drive  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm07-003"

FORM_CARD = dict(FORM_1575, id=CARD)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot650_cards_parse(rules):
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


def test_pilot650_cards_summon_activate_and_destroy(rules):
    """実カード: 手札から召喚し、起動してから闇の T1445 が
    タップした相手 T004 を攻撃して勝つと、T004 も T1445 も
    墓地へ行く。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T1445"] * 6,
               "bz": ["T1445"], "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001")
    played = {"done": False}

    # 召喚は _drive の main 分岐では拾えないため、専用の簡易駆動で
    # 召喚まで進め、その後 _drive に引き継ぐ。マナ6枚が同一 defn
    # のため pay_mana 決定自体が出ない（第645弾の教訓と同型）。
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
    # 召喚ループはターン1の攻撃決定に pass で答えたところで終わる
    # ため、実際の起動・攻撃は自分のターン2（turn 3）になる
    # （第648弾の cards テストと同型）。相手 T004 は相手ターン
    # 開始のアンタップで起きるため、ターン2開始時に付け直す
    # （tap_late。第648弾の教訓）。
    st = _drive(
        e, activate=True, attack_plan=((0, "T1445", "T004"),),
        stop=lambda e: _in_zone(e, "graveyard", 0, "T1445"),
        activate_defn=CARD, tap_late=(0, 1, "T004", 3))
    assert st["activated"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T004")  # 勝った証拠
    assert _in_zone(e, "graveyard", 0, "T1445")  # 勝っても墓地へ
    assert _in_zone(e, "bz", 0, CARD)
    assert e.s.cards[_bz_cid(e, 0, CARD)].tapped  # 起動コスト
