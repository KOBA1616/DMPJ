# -*- coding: utf-8 -*-
"""第901弾の実カード側: dmex08-160「オールサンライズ」。

次のラウンドは FORM_901 をそのまま提出する（補完は text＋abilities のみ）。

条項: 呪文全体が第901弾の新規語彙 op shield_deck_swap 1つ。
「自分のシールドゾーンにあるカードをすべてまとめてシャッフルし、
裏向きにして１つのシールドにする。その後、そのシールドの束と自分の
山札を入れ替える。（山札は１つのシールドになる）」
- alias の見込み: なし（partial に aliases 無し）。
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

TEXT_901 = ("自分のシールドゾーンにあるカードをすべてまとめてシャッフルし、"
            "裏向きにして１つのシールドにする。その後、そのシールドの束と"
            "自分の山札を入れ替える。（山札は１つのシールドになる）")

FORM_901 = {
    "id": "dmex08-160", "name": "オールサンライズ",
    "types": ["spell"], "civs": ["light"],
    "cost": 8, "mana": 1,
    "spell": [{"op": "shield_deck_swap"}],
    "text": TEXT_901,
    "source": {"official": "dmex08-160", "review": "pending"},
}

FORMS = {"dmex08-160": FORM_901}


def test_pilot901_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot901_cards_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot901_cards_form_matches_proto():
    """提出形はプロト T1946 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1946")
    assert FORM_901["spell"] == proto["spell"]
    for key in ("types", "civs", "cost", "mana", "text"):
        assert FORM_901[key] == proto[key], key


def test_pilot901_cards_registered():
    """ラウンド819で登録済み: converted にあり、rejects には無い。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex08-160" for r in rows)
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dmex08-160" for c in conv["cards"])
