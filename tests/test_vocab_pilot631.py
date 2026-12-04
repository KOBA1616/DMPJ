"""語彙パイロット第631弾: power_threshold_keyword_gain
（《彩空の精霊フォルテイン》の「パワーが6000以上の時、
「W・ブレイカー」を得る。パワーが12000以上の時、
「W・ブレイカー」のかわりに「T・ブレイカー」を得る」、
pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 閾値は常在型の条件原子 {power_ge: N}（第3段・共通基盤。
  印刷パワー＋他の常在修整で見る。評価中の常在型自身の
  修整は数に入らない）。登録先例: dm29-015 / dmr12-029
  の static {if: {power_ge: 6000}, mod: {breaks: 2}}。
- W・ブレイカーは mod: {breaks: 2}、T・ブレイカーは
  mod: {breaks: 3}（dmrp22-066 の T・ブレイカー付与と同形）。
- 「かわりに」は 6000 帯の static を
  if: {all: [{power_ge: 6000}, {not: {power_ge: 12000}}]}
  で書き、12000 帯と同時に有効にならないようにする。
  breaks は max 集約だが break_opts には両方が載り、
  choose_breaker で 2 を選べてしまうため、同時有効は
  許さない。
- T1556 フォルテイン型（印刷パワー 5000）。踏み台は
  T231 全体強化試験獣（自分のクリーチャー全員 +3000）。
  5000 → 1枚ブレイク、8000（T231×1）→ 2枚ブレイク、
  14000（T231×3）→ 3枚ブレイク。ブレイク後のシールド枚数で
  観測する。choose_breaker は選択肢が一意なら決定が出ない
  （ask の仕様）ため、全帯で出ないことが「有効な breaks 値が
  1つだけ」の証明になる。12000 帯で W・ブレイカーの static
  が同時に有効なら選択肢が [breaks:2, breaks:3] になって
  決定が出る。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1556 = ("このクリーチャーは、パワーが6000以上の時、"
             "「W・ブレイカー」を得る。パワーが12000以上の時、"
             "「W・ブレイカー」のかわりに「T・ブレイカー」を得る。")

FORM_1556 = {
    "id": "T1556", "name": "T1556 フォルテイン型",
    "types": ["creature"], "civs": ["light"],
    "cost": 7, "power": 5000,
    "races": ["エンジェル・コマンド"], "mana": 1,
    "text": TEXT_1556,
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

CREATURE = "T1556"
BOOST = "T231"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot631_parse_and_skeleton():
    d = find(PROTO, "T1556")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1556
    parse_card(d, TABLES)


def test_pilot631_form_matches_json_schema():
    import copy
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1556)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot631_invalid_forms():
    bad = {**FORM_1556,
           "abilities": [{**FORM_1556["abilities"][0],
                          "if": {"power_ge": "6000"}}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, stop, limit=400):
    """T1556 でプレイヤーを1回攻撃し、choose_breaker の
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
            want = f"attack:{CREATURE}:player"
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
              {"bz": [CREATURE] + [BOOST] * boosts,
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


def test_pilot631_below_threshold_breaks_one(rules):
    """印刷パワー 5000（閾値未満）→ 1枚ブレイク。"""
    _run(rules, 0, 4)


def test_pilot631_w_band_breaks_two(rules):
    """T231×1 でパワー 8000（6000帯）→ 2枚ブレイク。"""
    _run(rules, 1, 3)


def test_pilot631_t_band_breaks_three(rules):
    """T231×3 でパワー 14000（12000帯）→ 3枚ブレイク。
    W・ブレイカーの static は同時に有効にならないため
    choose_breaker は出ない。"""
    _run(rules, 3, 2)
