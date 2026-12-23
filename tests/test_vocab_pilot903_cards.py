# -*- coding: utf-8 -*-
"""第903弾の実カード側: dm25ex1-089「ビッグバン・ラピア」。

次のラウンドは FORM_903 をそのまま提出する（補完は text＋abilities のみ）。

条項: 超魂Xの付与形（第126弾）で、確立済みの evolve_base_any（第232弾）＋
evolve_civ_any（第304弾）の許可に other フィルタ {races: [フェニックス]} を付けた
choukon static。「このクリーチャーが、好きな文明の好きな種族であるかのように、
このクリーチャーからフェニックス・クリーチャーを進化させてもよい。」
- alias の見込み: なし（partial に aliases の記載なし）。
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

TEXT_903 = ("このクリーチャーを、自分の墓地またはマナゾーンから召喚してもよい。\n"
            "超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\n"
            "このクリーチャーが、好きな文明の好きな種族であるかのように、このクリーチャーから"
            "フェニックス・クリーチャーを進化させてもよい。")

FORM_903_ABILITIES = [
    {"kind": "static", "choukon": True, "affects": "self",
     "mod": {"allow": [
         {"action": "evolve_base_any", "other": {"races": ["フェニックス"]}},
         {"action": "evolve_civ_any", "other": {"races": ["フェニックス"]}}]}},
]

FORM_903 = {
    "id": "dm25ex1-089", "name": "ビッグバン・ラピア",
    "types": ["creature"], "civs": ["darkness", "fire", "nature"],
    "cost": 3, "mana": 1, "power": 5000,
    "races": ["ファイアー・バード", "フュージョナー"],
    "keywords": ["summon_from_graveyard", "summon_from_mana"],
    "text": TEXT_903,
    "abilities": FORM_903_ABILITIES,
    "source": {"official": "dm25ex1-089", "review": "pending"},
}

FORMS = {"dm25ex1-089": FORM_903}


def test_pilot903_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot903_cards_form_matches_json_schema():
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


def test_pilot903_cards_form_matches_proto():
    """提出形はプロト T1962 と同一（id・name・text・source を除く全項目）。"""
    proto = find(PROTO, "T1962")
    assert FORM_903["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races", "keywords"):
        assert FORM_903[key] == proto[key], key


def test_pilot903_cards_registered():
    """ラウンド821で登録済み。converted にあり、rejects に無い。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = next(c for c in conv["cards"] if c["id"] == "dm25ex1-089")
    assert reg["text"] == TEXT_903
    assert reg["abilities"] == FORM_903_ABILITIES
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm25ex1-089" for r in rows)
