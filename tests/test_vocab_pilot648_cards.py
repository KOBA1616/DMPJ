"""第648弾 battle_replacement の実カードテスト。
dmr19-032《宇宙 ロケットマン》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot648.py）とは別 invocation
で実行すること。登録形は提出形と一致（同名別刷りなし）。

実挙動は T1573 型と同形で、実カードで次を確認する。
- 手札から召喚でき（水コスト2）、翌ターンにタップした相手
  クリーチャーへ攻撃すると、バトルの代わりに自分の別
  クリーチャーが手札に戻り、バトルは起きない
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot648 import FORM_1573, _drive  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dmr19-032"

FORM_CARD = dict(FORM_1573, id=CARD)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot648_cards_parse(rules):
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


def test_pilot648_cards_summon_and_replace(rules):
    """実カード: 手札から召喚し、翌ターンにタップした相手
    クリーチャーへ攻撃すると、自分の別クリーチャーが手札に
    戻りバトルは起きない。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T1482"] * 2,
               "bz": ["T001"], "shield": ["T001"] * 5},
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
    # 停止条件は「場の T001（この cid）が手札にあること」で取る。
    # 手札枚数だけの判定だと、ターン2開始のドローで引いた T001
    # （フィラー）と区別が付かない。
    my_t001 = _bz_cid(e, 0, "T001")
    # 相手ターン1のアンタップを跨ぐため、自分のターン2開始時に
    # 相手 T001 をタップしてから攻撃する。
    st = _drive(
        e, attack_plan=((0, CARD, "T001"),),
        stop=lambda e: e.s.cards[my_t001].zone == "hand",
        pick_defn="T001", tap_late=(0, 1, "T001", 3))
    assert st["attacked"] == 1
    assert st["tapped_late"]
    assert st["choose_cards"] == 1
    assert st["choose_replacement"] == 0
    assert e.s.cards[my_t001].zone == "hand"
    assert _in_zone(e, "bz", 0, CARD)
    assert _in_zone(e, "bz", 1, "T001")
    assert not _in_zone(e, "graveyard", 0, "T001")
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert len(e.zlist("shield", 1)) == 5
