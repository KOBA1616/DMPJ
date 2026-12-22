# -*- coding: utf-8 -*-
"""第890弾の実カード側: dm23bd7-008「偽衒学者の交渉」。

ラウンド808で登録済み。登録後の確認（FORM_890 の parse＋schema＋
registered＋spell 一致）は本ファイルで行う。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

TEXT_890 = ("S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずに"
            "すぐ唱えてもよい）\nプレイヤーを２人選ぶ。それらのプレイヤーはカードを３枚まで引く。"
            "\nプレイヤーを２人選ぶ。それらのプレイヤーは自身の山札の上から１枚目をシールド化する。")

FORM_890 = {
    "id": "dm23bd7-008", "name": "偽衒学者の交渉",
    "types": ["spell"], "civs": ["light", "water"],
    "cost": 5, "mana": 1,
    "text": TEXT_890,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "repeat", "times": 3, "body": [
            {"op": "may", "body": [{"op": "draw", "count": 1}]},
        ]},
        {"op": "repeat", "times": 3, "body": [
            {"op": "may", "player": "opp", "body": [
                {"op": "draw", "count": 1, "player": "opp"}]},
        ]},
        {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "shield", "reason": "charge"},
        {"op": "move",
         "select": {"zone": "deck", "owner": "opp", "from_top": 1},
         "to": "shield", "reason": "charge"},
    ],
    "source": {"official": "dm23bd7-008", "review": "pending"},
}


def test_pilot890_cards_parse():
    assert parse_card(copy.deepcopy(FORM_890), TABLES) is not None


def test_pilot890_cards_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_890)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot890_cards_spell_matches_proto():
    """提出形の spell は T1899 の spell と同一。
    次のラウンドはこの形をそのまま提出する。"""
    assert FORM_890["spell"] == find(PROTO, "T1899")["spell"]


def test_pilot890_cards_registered():
    """登録後: dm23bd7-008 は converted にあり、rejects に無い（ラウンド808）。
    alias promoy23-096 が source に自動付与される。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = [c for c in conv["cards"] if c["id"] == "dm23bd7-008"]
    assert len(reg) == 1
    assert reg[0]["spell"] == FORM_890["spell"]
    assert reg[0].get("keywords") == ["s_trigger"]
    assert reg[0]["source"].get("aliases") == ["promoy23-096"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm23bd7-008" for r in rows)
