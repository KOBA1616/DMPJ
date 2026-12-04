"""語彙パイロット第549弾の実カード parse テスト（ラウンド583で登録）。

double_freeze 家族:
- dm37-019 海王聖霊ウナ・アラーナ: 新設キーワード double_freeze
  （freeze の2体版）＋ tap_entry ＋ W・ブレイカー
実挙動は proto の相手役（T001/T002）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import answer  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_019 = {
    "id": "dm37-019", "name": "海王聖霊ウナ・アラーナ",
    "types": ["creature"], "civs": ["light", "water"], "cost": 7,
    "power": 6500,
    "races": ["ポセイディア・ドラゴン", "エンジェル・コマンド"],
    "mana": 1, "keywords": ["double_freeze", "double_breaker"],
    "tap_entry": True,
    "text": "マナゾーンに置く時、このカードはタップして置く。\n"
            "ダブル・フリーズ(このクリーチャーが相手プレイヤーを攻撃して"
            "ブロックされなかった時、バトルゾーンにある相手のクリーチャーを"
            "２体まで選び、タップしてもよい。そのクリーチャーは、次の相手の"
            "ターンのはじめにアンタップされない)\n"
            "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)",
}


def test_019_parse_and_skeleton():
    d = find(CONV, "dm37-019")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_019
    parse_card(d, TABLES)


def test_019_double_freeze_behavior():
    """実カードの攻撃（ブロックなし）で相手2体が凍結される。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["dm37-019"]},
        "p1": {"bz": ["T001", "T002"], "shield": ["T001"] * 5},
        "seed": 583})
    targets = [c for c in e.zlist("bz", 1)
               if e.s.cards[c].controller == 1]
    assert len(targets) == 2
    answer(e, "attack", "attack:dm37-019:player")
    for _ in range(200):
        if all(e.s.cards[c].tapped for c in targets):
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") in targets]
            e.answer(idx if idx else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert all(e.s.cards[c].tapped for c in targets)
