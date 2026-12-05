"""第596弾の実カード parse テスト: dm23bd6-005
アカシック・A / 「アサルト！やっちまいな！」
（trigger_when_entered_without_tapping_mana、pure 1件）。

登録形の照合（source を除く完全一致）と、実カードでの
無償出場破壊の再確認（proto 側の検証は
test_vocab_pilot596.py。実カードは scenario.build を
直接使うため、このファイルも DMSIM_SKIP_CONVERTED を
外して full_rules で読む）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"

TEXT = ('アカシック・A： 相手のターン中、相手のクリーチャーが'
        'マナゾーンのカードをタップせずに出た時、その'
        'クリーチャーを破壊する。／「アサルト！やっちまいな！」： '
        'S・トリガー\n各相手のクリーチャーを、相手１人に'
        'つきパワーの合計が9000以下になるよう、それぞれ'
        '２体まで選び、破壊する。')

FORM = {
    "id": "dm23bd6-005",
    "name": "アカシック・A / 「アサルト！やっちまいな！」",
    "faces": [
        {"name": "アカシック・A",
         "types": ["creature"], "civs": ["fire"], "cost": 4,
         "power": 3000,
         "races": ["アーマード・ワイバーン", "ヒューマノイド"],
         "mana": 1,
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz",
                       "subject": {"owner": "opp",
                                   "filter": {"types": ["creature"]}},
                       "unpaid": True},
              "if": {"is_turn": "opp"},
              "effect": [{"op": "destroy",
                          "select": {"ref": "event.subject"}}]}]},
        {"name": "「アサルト！やっちまいな！」",
         "types": ["spell"], "civs": ["fire"], "cost": 7,
         "mana": 1, "keywords": ["s_trigger"],
         "spell": [{"op": "destroy",
                    "select": {"zone": "bz", "owner": "opp",
                               "filter": {"types": ["creature"]},
                               "count": 2, "up_to": True,
                               "total_power_le": 9000}}]},
    ],
    "text": TEXT,
}


def test_dm23bd6_005_form():
    d = find(CONV, "dm23bd6-005")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_dm23bd6_005_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        rows = (ROOT / "data" / "cards" / name).read_text()
        assert "dm23bd6-005" not in rows


def test_dm23bd6_005_destroys_unpaid_entry():
    """実カード: 相手のターン終わりに無償で出た
    ラクリマ・クロウラーは破壊される。"""
    rules = full_rules()
    e = scenario.build(
        rules,
        {"p0": {"bz": ["dm23bd6-005"], "mana": ["T001"],
                "shield": ["T001"] * 5},
         "p1": {"hand": ["dm22rp1-002", "T241"],
                "mana": ["T009"] * 5, "shield": ["T001"] * 5},
         "filler": "T001", "seed": 1, "deck_size": 20})
    p0_charges = 0
    for _ in range(900):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            p0_charges += 1
            if p0_charges >= 2:
                break
        if d["kind"] == "main" and d["player"] == 1 \
                and "play:T241" in keys:
            e.answer([keys.index("play:T241")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("p0 の2回目の charge に到達しなかった")
    gy1 = [e.s.cards[c].defn for c in e.zlist("graveyard", 1)]
    assert "dm22rp1-002" in gy1
    assert "dm22rp1-002" not in [e.s.cards[c].defn
                                 for c in e.bz_tops(1)]
