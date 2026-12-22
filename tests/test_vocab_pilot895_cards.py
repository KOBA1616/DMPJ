# -*- coding: utf-8 -*-
"""第895弾の実カード側: dmex03-023「松本大大大先生」。

次のラウンドは FORM_895 をそのまま提出する（alias の見込みなし。補完は
text＋abilities のみ。dmex03-023 の partial は骨格＋text 断片のみで、
abilities は本弾で新しく足す）。

dmex03-023 の条項（1件のみ）:
- static {affects: {owner: you, zone: hand, filter: {types: [creature],
  illustrator: "Shigenobu Matsumoto"}}, mod: {cost: -1, cost_min: 0}}
  （T1920 の軽減形と同一。dm21-051 の確立形。「してもよい」は常在型として
  登録する＝エンジンのコスト計算は任意適用を区別しない。下限は公式文
  「コストは０以下にならない」より cost_min: 0）。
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

TEXT_895 = ("自分の、イラストレーター名がShigenobu Matsumotoのクリーチャーの"
            "召喚コストを１少なくしてもよい。ただし、コストは０以下にならない。")

FORM_895 = {
    "id": "dmex03-023", "name": "松本大大大先生",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 3000, "races": ["ヒューマノイド"], "mana": 1,
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"types": ["creature"],
                                "illustrator": "Shigenobu Matsumoto"}},
         "mod": {"cost": -1, "cost_min": 0}},
    ],
    "text": TEXT_895,
    "source": {"official": "dmex03-023", "review": "pending"},
}


def test_pilot895_cards_parse():
    assert parse_card(copy.deepcopy(FORM_895), TABLES) is not None


def test_pilot895_cards_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_895)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot895_cards_form_matches_proto():
    """提出形の軽減条項はプロト T1920 と同一。"""
    assert FORM_895["abilities"][0] == find(PROTO, "T1920")["abilities"][0]


def test_pilot895_cards_still_rejected():
    """ラウンド813で対象を登録済み。gaps は [illustrator_filter] のみだった。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dmex03-023" for c in conv["cards"])
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex03-023" for r in rows)
