# -*- coding: utf-8 -*-
"""第906弾の実カード側: dm19-s03「超神星マーキュリー・ギガブリザード」。

次のラウンド824は FORM_906 をそのまま提出する（補完は text＋abilities のみ）。
partial は evolve_from を1種族だけ仮置きしたもの（注記「進化GVを表せないため
unsupported に残した」）だが、登録済み dm19-007（同 DM19、同文言）が
evolve_from: {races: [3種族]}＋evolve_count: 3 の確立形のため、FORM_906 は
3種族＋evolve_count: 3 で書く。

条項:
- 進化GV（dm19-007 の確立形）: evolve_from: {races: [グレートメカオー,
  グランド・デビル, リキッド・ピープル]}＋evolve_count: 3。
- メテオバーン（第892・905弾の execute 置換形）: replace {when: {event: execute,
  subject: {filter: {types: [spell]}}}, if: {exists: {under_of: self}},
  optional: true, instead: [move {under_of: self, count: 1} → graveyard,
  move {ref: event.subject} → graveyard]}（公式文に「相手の」限定が無いため
  when に player は付けない。第905弾の player: opp 付きとは異なる）。
- T・ブレイカー（partial の keywords に銀行済み）。
- alias の見込み: なし。real / real_akashic / proto / converted に
  「マーキュリー・ギガブリザード」の言及は rejects の本行のみ（ラウンド側で
  照合すること）。stale 除去の見込み: なし。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

TEXT_906 = ("進化GV-自分のグレートメカオー、グランド・デビル、リキッド・ピープルのいずれか３体を重ねた上に置く。\n"
            "メテオバーン - 呪文の効果が実行される時、このクリーチャーの下にあるカードを１枚選び墓地に置いてもよい。そうした場合、その呪文は効果を失い、持ち主の墓地に置かれる。\n"
            "T・ブレイカー(このクリーチャーはシールドを３枚ブレイクする)")

REPLACE_906 = {
    "kind": "replace",
    "when": {"event": "execute", "subject": {"filter": {"types": ["spell"]}}},
    "if": {"exists": {"under_of": "self"}},
    "optional": True,
    "instead": [
        {"op": "move", "select": {"under_of": "self", "count": 1},
         "to": "graveyard", "reason": "put"},
        {"op": "move", "select": {"ref": "event.subject"},
         "to": "graveyard", "reason": "put"},
    ],
}

FORM_906 = {
    "id": "dm19-s03", "name": "超神星マーキュリー・ギガブリザード",
    "types": ["creature", "evolution"], "civs": ["water"], "cost": 5,
    "mana": 1, "power": 15000, "races": ["フェニックス"],
    "evolve_from": {"races": ["グレートメカオー", "グランド・デビル",
                               "リキッド・ピープル"]},
    "evolve_count": 3, "keywords": ["triple_breaker"], "text": TEXT_906,
    "abilities": [copy.deepcopy(REPLACE_906)],
    "source": {"official": "dm19-s03", "review": "pending"},
}

FORMS = {"dm19-s03": FORM_906}


def test_pilot906_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot906_cards_form_matches_json_schema():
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


def test_pilot906_cards_form_matches_proto():
    """提出形はプロト T1977 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1977")
    assert FORM_906["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text", "evolve_from", "evolve_count"):
        assert FORM_906[key] == proto[key], key


def test_pilot906_cards_registered():
    """ラウンド824で登録済み。converted にあり、rejects に無い。
    submit の text 走査が keywords に meteor_burn（メテオバーン）を追加した
    ため、登録形は FORM_906 に keywords: [meteor_burn, triple_breaker] を
    付けたものと完全一致する（それ以外の全項目は FORM_906 と同一）。"""
    import yaml
    conv = yaml.safe_load(CONV.read_text(encoding="utf-8"))
    reg = next(c for c in conv["cards"] if c["id"] == "dm19-s03")
    assert reg == {**FORM_906, "keywords": ["meteor_burn", "triple_breaker"]}
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm19-s03" for r in rows)
