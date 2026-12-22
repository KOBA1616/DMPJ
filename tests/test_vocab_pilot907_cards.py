# -*- coding: utf-8 -*-
"""第907弾の実カード側: dmex08-152「消王ケシカス」。

次のラウンド825は FORM_907 をそのまま提出する（補完は text＋abilities のみ）。
- trigger_negation（新規語彙＋最小エンジン修正）: replace {when: {event:
  trigger, subject: {owner: opp, filter: {types: [creature]}}}, optional:
  true, instead: [move self → graveyard, reason: destroy]}。誘発の否認は
  収集時に決める必要があり（誘発型能力として書くとターン・プレイヤーの
  待機が先に解決してしまう）、_collect_triggers の自身の出た時誘発の収集
  地点で新タスク deny_trigger へ諮問を委ねる。
- alias の見込み: promoy16-042（partial の source.aliases 記載。提出前に
  照合すること）。stale 除去の見込み: なし。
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

TEXT_907 = ("相手のクリーチャーがバトルゾーンに出て、その能力がトリガーする時、「ノーン!!」と叫びながら"
            "このクリーチャーを破壊してもよい。そうしたら、その能力はトリガーしない。"
            "（例えば、「このクリーチャーがバトルゾーンに出た時」で始まる能力はトリガーしない）")

REPLACE_907 = {
    "kind": "replace",
    "when": {"event": "trigger",
             "subject": {"owner": "opp", "filter": {"types": ["creature"]}}},
    "optional": True,
    "instead": [{"op": "move", "select": {"ref": "self"},
                 "to": "graveyard", "reason": "destroy"}],
}

FORM_907 = {
    "id": "dmex08-152", "name": "消王ケシカス",
    "types": ["creature"], "civs": ["zero"], "cost": 5, "mana": 1,
    "power": 5000, "races": ["ジョーカーズ"], "text": TEXT_907,
    "abilities": [copy.deepcopy(REPLACE_907)],
    "source": {"official": "dmex08-152", "review": "pending"},
}

FORMS = {"dmex08-152": FORM_907}


def test_pilot907_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot907_cards_form_matches_json_schema():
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


def test_pilot907_cards_form_matches_proto():
    """提出形はプロト T1981 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1981")
    assert FORM_907["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races", "text"):
        assert FORM_907[key] == proto[key], key


def test_pilot907_cards_registered():
    """ラウンド825で登録済み（alias promoy16-042 付き）。"""
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    c = next(x for x in conv["cards"] if x["id"] == "dmex08-152")
    assert c["abilities"] == FORM_907["abilities"]
    assert c["source"]["aliases"] == ["promoy16-042"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex08-152" for r in rows)
