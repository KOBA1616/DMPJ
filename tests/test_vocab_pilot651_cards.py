"""第651弾 reveal_until_put の実カードテスト。
dmr05-s03《偽りの名オレオレ・ライオネル》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot651.py）とは別 invocation
で実行すること。登録形は提出形と一致（単独印刷・alias なし）。

実挙動は T1576 型と同形で、実カードで次を確認する。
- 攻撃時にガチンコ・ジャッジ（山札トップ T1540 対 相手 T001）に
  勝つと、ブロッカー T004 が出るまで山札を公開し、may で yes と
  答えると T004 がバトルゾーンに出る
- 負けると may は提示されず、T004 は山札に残る
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot651 import FORM_1576  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dmr05-s03"

FORM_CARD = dict(
    FORM_1576,
    id=CARD,
    # submit が text を公式生テキスト（by_product 準拠: 改行は単独 \n、
    # ガチンコの注釈は半角括弧）に正規化したため、登録形ベースで照合する。
    text="ブロッカー\nこのクリーチャーが攻撃する時、相手とガチンコ・ジャッジする。自分が勝ったら、「ブロッカー」を持つクリーチャーが出るまで自分の山札の上からカードをすべてのプレイヤーに見せ、そのクリーチャーをバトルゾーンに出してもよい。その後山札をシャッフルする。(ガチンコ・ジャッジ：各プレイヤーは自身の山札の上から１枚目を見せ、それを一番下に置く。そのカードのコストが相手以上であれば、自分の勝ちとする)\nW・ブレイカー",
)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot651_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert not d["source"].get("aliases")
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def _drive_cards(rules, deck0, deck1, may_answer=True):
    """実カードで攻撃し、ガチンコ→reveal_until→may→shuffle を進める。
    攻撃本体の choose_shields が提示されたらそこで止めて返す。"""
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5, "deck": deck0},
              {"shield": ["T001"] * 5, "deck": deck1},
              filler="T001", deck_size=20)
    state = {"saw_may": False, "attacked": 0}
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_shields":
            return e, state
        if kind == "yes_no":
            state["saw_may"] = True
            e.answer([0 if may_answer else 1])
        elif kind == "attack" and d.get("player") == 0:
            if f"attack:{CARD}:player" in keys:
                e.answer([keys.index(f"attack:{CARD}:player")])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d.get("player") == 0:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("choose_shields に到達しなかった")


def test_pilot651_cards_win_and_put(rules):
    """実カード: 勝ち → T004 がバトルゾーンに出る。"""
    e, st = _drive_cards(rules,
                         ["T004", "T001", "T001", "T1540"],
                         ["T001"], may_answer=True)
    assert st["attacked"] == 1
    assert st["saw_may"]
    assert _in_zone(e, "bz", 0, "T004")
    assert len(e.zlist("deck", 0)) == 23


def test_pilot651_cards_lose_no_reveal(rules):
    """実カード: 負け → may は提示されず、T004 は山札に残る。"""
    e, st = _drive_cards(rules,
                         ["T004", "T001", "T001", "T001"],
                         ["T1540"], may_answer=True)
    assert st["attacked"] == 1
    assert not st["saw_may"]
    assert not _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "deck", 0, "T004")
    assert len(e.zlist("shield", 0)) == 5
