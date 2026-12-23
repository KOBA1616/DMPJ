# -*- coding: utf-8 -*-
"""第909弾の実カード側: dmex10-024「デモニオの鬼時計」。

次のラウンド827は FORM_909 をそのまま提出する（補完は text＋abilities のみ）。
partial はドローのみ銀行済み。alias の見込み: なし。
real / proto / converted に「デモニオの鬼時計」の言及は
rejects の本行と by_product/ex10.jsonl の公式行のみ（ラウンド側で照合すること）。
stale 除去の見込み: なし。

条項:
- 鬼タイムの上書き（第909弾の新 op oni_time）: spell [{op: oni_time},
  {op: draw, count: 1}]。このターン、自分の鬼タイム能力をシールド合計
  6つ以下であるかのように使う。
- ドロー1枚: partial の spell と同一。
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

TEXT_909 = ("このターン、自分と相手のシールドの数が合計６つ以下であるかのように、自分の「鬼タイム」能力を使う。\n"
            "カードを１枚引く。")

FORM_909 = {
    "id": "dmex10-024", "name": "デモニオの鬼時計",
    "types": ["spell"], "civs": ["darkness", "fire"], "cost": 3,
    "races": ["鬼札王国"], "mana": 1, "text": TEXT_909,
    "spell": [{"op": "oni_time"}, {"op": "draw", "count": 1}],
    "source": {"official": "dmex10-024", "review": "pending"},
}

FORMS = {"dmex10-024": FORM_909}


def test_pilot909_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot909_cards_form_matches_json_schema():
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


def test_pilot909_cards_form_matches_proto():
    """提出形はプロト T1989 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1989")
    assert FORM_909["spell"] == proto["spell"]
    for key in ("types", "civs", "cost", "mana", "races", "text"):
        assert FORM_909[key] == proto[key], key


def test_pilot909_cards_registered():
    """ラウンド827で登録済み: converted にあり、rejects には無い。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    found = [c for c in conv["cards"] if c["id"] == "dmex10-024"]
    assert len(found) == 1
    assert found[0]["spell"] == FORM_909["spell"]
    assert found[0]["text"] == FORM_909["text"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex10-024" for r in rows)
