# -*- coding: utf-8 -*-
"""第913弾の実カード側: dm39-005「ファイナル・ドッペル」。

次のラウンド831は FORM_913 をそのまま提出する（補完は text＋abilities のみ）。
partial のソウル進化・攻撃時誘発・マナタップ条項は銀行済み（第913弾の語彙で
完成）。alias の見込み: なし（partial の source.aliases は無く、real／
real_akashic／proto／converted に「ファイナル・ドッペル」の言及は rejects の
本行のみ。ラウンド側で提出前に照合すること）。stale 除去の見込み: なし。

条項:
- マナゾーンに置く時タップ（enter_mana_tapped: true。第913弾で配線。登録済み
  ボンガボンガの同項目も同時に生きる）。
- ソウル進化（第913弾）: evolve_from {souls_share_ref: {ref: self}}。本カードは
  H・ソウル〜B・ソウルを6種すべて持つ。
- 攻撃時誘発（第913弾）: may＋discard {zone: hand, count: 2, filter:
  {types: [creature], souls_share_ref: {ref: self}}}＋untap {ref: self}。
- W・ブレイカーはキーワード double_breaker。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot913 import SOULS_6, TEXT_2012, _attack_trigger  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_913 = {
    "id": "dm39-005", "name": "ファイナル・ドッペル",
    "types": ["creature", "evolution"], "civs": ["water", "nature"],
    "cost": 7, "power": 8000, "races": ["ソウル・コマンド"], "mana": 1,
    "keywords": ["double_breaker"], "souls": SOULS_6,
    "enter_mana_tapped": True,
    "evolve_from": {"souls_share_ref": {"ref": "self"}},
    "text": TEXT_2012,
    "abilities": [_attack_trigger()],
    "source": {"official": "dm39-005", "review": "pending",
               "notes": "第913弾の形。ソウル6種は公式 wiki のカード面どおり。進化元条件と攻撃時誘発は souls_share_ref {ref: self}（第913弾）。マナタップは enter_mana_tapped（第913弾で配線）。"},
}

FORMS = {"dm39-005": FORM_913}


def test_pilot913_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot913_cards_form_matches_json_schema():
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


def test_pilot913_cards_form_matches_proto():
    """提出形はプロト T2012 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T2012")
    assert FORM_913["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text", "souls", "enter_mana_tapped",
                "evolve_from"):
        assert FORM_913[key] == proto[key], key


def test_pilot913_cards_registered():
    """2026-12-14 の形式内移植（5e5af29e）で登録済み。converted にあり、rejects に無い（登録前の確認から更新）。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dm39-005" for c in conv["cards"])
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm39-005" for r in rows)
