"""第631弾 power_threshold_keyword_gain の実カードテスト。
dm24-011《彩空の精霊フォルテイン》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot631.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1556 型と同形で、実カードで次を確認する。
- 印刷パワー 5000（閾値未満）→ 1枚ブレイク
- T231×1 でパワー 8000（6000帯）→ 2枚ブレイク
- T231×3 でパワー 14000（12000帯）→ 3枚ブレイク
  （W・ブレイカーの static と同時有効にならないため
  choose_breaker は出ない）
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm24-011"
BOOST = "T231"

TEXT_011 = ("このクリーチャーは、パワーが6000以上の時、"
            "「W・ブレイカー」を得る。パワーが12000以上の時、"
            "「W・ブレイカー」のかわりに「T・ブレイカー」を得る。")

FORM_011 = {
    "id": CARD, "name": "彩空の精霊フォルテイン",
    "types": ["creature"], "civs": ["light"],
    "cost": 7, "power": 5000,
    "races": ["エンジェル・コマンド"], "mana": 1,
    "text": TEXT_011,
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"all": [{"power_ge": 6000},
                        {"not": {"power_ge": 12000}}]},
         "mod": {"breaks": 2}},
        {"kind": "static", "affects": "self",
         "if": {"power_ge": 12000},
         "mod": {"breaks": 3}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot631_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_011
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _drive(e, stop, limit=400):
    """実カードでプレイヤーを1回攻撃し、choose_breaker の
    有無とブレイク後のシールド枚数を記録する。"""
    state = {"attacked": False, "breaker_opts": [],
             "shields_chosen": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif kind == "attack":
            want = f"attack:{CARD}:player"
            if want in keys and not state["attacked"]:
                state["attacked"] = True
                e.answer([keys.index(want)])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_breaker":
            state["breaker_opts"] = list(keys)
            e.answer([max(range(len(keys)),
                          key=lambda i: int(keys[i].split(":")[1]))])
        elif kind == "choose_shields":
            # ブレイクは1回の決定で min 枚まとめて選ぶ
            ans = list(range(d["min"]))
            state["shields_chosen"] += len(ans)
            e.answer(ans)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _run(rules, boosts, expect_shields):
    e = setup(rules,
              {"bz": [CARD] + [BOOST] * boosts,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, stop=lambda e: len(e.zlist("shield", 1))
                == expect_shields)
    assert st["attacked"]
    # choose_breaker が出ない＝有効な breaks 値が1つだけ
    assert st["breaker_opts"] == []
    assert st["shields_chosen"] == 5 - expect_shields
    assert len(e.zlist("shield", 1)) == expect_shields
    return st


def test_pilot631_cards_below_threshold_breaks_one(rules):
    """実カード: 印刷パワー 5000（閾値未満）→ 1枚ブレイク。"""
    _run(rules, 0, 4)


def test_pilot631_cards_w_band_breaks_two(rules):
    """実カード: T231×1 でパワー 8000（6000帯）→ 2枚ブレイク。"""
    _run(rules, 1, 3)


def test_pilot631_cards_t_band_breaks_three(rules):
    """実カード: T231×3 でパワー 14000（12000帯）→ 3枚ブレイク。"""
    _run(rules, 3, 2)
