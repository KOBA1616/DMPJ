# -*- coding: utf-8 -*-
"""第914弾の実カード側: dmex19-007「∞大龍 ゲンムエンペラー」。

次のラウンド831は FORM_914 をそのまま提出する（補完は text＋abilities のみ）。
partial の出た時ミルは op: mill のままでは登録できないため、第765弾の確立形
move {select: {zone: deck, owner: you, from_top: 8}, to: graveyard,
reason: put} に書き換えてある（partial の断片の置き換え）。
alias の見込み: なし（partial の source.aliases は無く、real／real_akashic／
proto／converted に「ゲンムエンペラー」の言及は rejects の本行のみ。ラウンド側で
提出前に照合すること）。stale 除去の見込み: なし。

条項:
- ムゲンクライム ４（partial 銀行済み）: 面宣言 {tap: 4, cost: 4,
  civs: [darkness]}。
- 出た時ミル（partial の op: mill を move 形に置き換え）: may［山札の上8枚→
  墓地］。
- 墓地のクリーチャーへのムゲンクライム [dd03] 付与（第914弾の新 mod キー）:
  static affects {zone: graveyard, owner: you, filter: {types: [creature]}}
  ＋mod {mugen_climb: {tap: 3, cost: 3, civs: [darkness]}}。
- 自分のクリーチャーへのセイバー：闇のドラゴン付与（第914弾の mod.gain）:
  static affects {zone: bz, owner: you, filter: {types: [creature]}}
  ＋mod.gain［dm05-050 と同形のセイバー置換。対象は闇のドラゴン＝filter
  {civs: [darkness], race_has: ドラゴン, types: [creature]}］。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot914 import (  # noqa: E402
    TEXT_GENMU, _climb_grant_static, _enter_trigger, _saver_grant_static)

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_914 = {
    "id": "dmex19-007", "name": "∞大龍 ゲンムエンペラー",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 8, "power": 8888, "races": ["∞・ドラゴン", "チーム零"],
    "mana": 1,
    "mugen_climb": {"tap": 4, "cost": 4, "civs": ["darkness"]},
    "keywords": ["double_breaker"],
    "text": TEXT_GENMU,
    "abilities": [_enter_trigger(), _climb_grant_static(),
                  _saver_grant_static()],
    "source": {"official": "dmex19-007", "review": "pending",
               "notes": "第914弾の形。出た時ミルは partial の op: mill を第765弾の move 形に置き換え。墓地へのムゲンクライム [dd03] 付与は新 mod キー mugen_climb。セイバー：闇のドラゴン付与は mod.gain の確立形（dm05-050 と同形）。"},
}

FORMS = {"dmex19-007": FORM_914}


def test_pilot914_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot914_cards_form_matches_json_schema():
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


def test_pilot914_cards_form_matches_proto():
    """提出形はプロト T2016 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T2016")
    assert FORM_914["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text", "mugen_climb"):
        assert FORM_914[key] == proto[key], key


def test_pilot914_cards_registered():
    """ラウンド831で登録後: converted にあり、rejects にない。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex19-007" for r in rows)
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dmex19-007" for c in conv["cards"])
