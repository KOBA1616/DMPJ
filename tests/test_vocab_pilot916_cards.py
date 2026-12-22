# -*- coding: utf-8 -*-
"""第916弾の実カード側: dm26ex4-017「切札電融 モモムゲン」。

次のラウンド834は FORM_916 をそのまま提出する（補完は text＋abilities のみ。
partial は null）。infinite_cost_power はドリフト（cost 999／power
1073741824／mugen_climb {tap: 5, cost: 5, civs: [water, darkness, fire,
nature]}）。ignore_spell_effects は新形 ignore_effects_from
{not_multicolor: true}＋実行時 enforcement。first_time 攻撃→アンタップは
dmr09-008 形。static_if exists タップ→grant [blocker] は dm26sd1-o008＋
dm23rp2x-022 形。

alias の見込み: dm26ex4-sec019（同カードのシークレット版。提出前に照合する
こと。過去の sec 版は alias 付与と別登録の両方の前例あり）。
infinite_cost_power＋ignore_spell_effects 家族は dm26ex4-017 の1件で解消
見込み（dm26ex4-sec019 を alias に畳む場合）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot916 import TEXT_MOMO, _momomugen_abilities  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_916 = {
    "id": "dm26ex4-017", "name": "切札電融 モモムゲン",
    "types": ["creature"], "civs": ["water", "darkness", "fire", "nature"],
    "cost": 999, "power": 1073741824,
    "races": ["ディスペクター", "∞マスター・ドラゴン", "ヒーロー・ドラゴン", "ジョーカーズ"],
    "mana": 1,
    "mugen_climb": {"tap": 5, "cost": 5,
                    "civs": ["water", "darkness", "fire", "nature"]},
    "keywords": ["ex_life", "world_breaker"],
    "text": TEXT_MOMO, "abilities": _momomugen_abilities(),
    "source": {"official": "dm26ex4-017", "review": "pending",
               "notes": "第916弾の形。∞コスト／∞パワーはドリフト（cost 999／power 1073741824／ムゲンクライム [wdfn05]）。「多色ではない能力と呪文の効果を無視」は新形 ignore_effects_from {not_multicolor: true}＋実行時 enforcement（第887弾の chars-only 債務も修復）。初回攻撃アンタップは dmr09-008 形。タップ持ち条件のブロッカー付与は static_if exists＋grant 形。"},
}

FORMS = {"dm26ex4-017": FORM_916}


def test_pilot916_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot916_cards_form_matches_json_schema():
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


def test_pilot916_cards_form_matches_proto():
    """提出形はプロト T2028 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T2028")
    assert FORM_916["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text", "mugen_climb"):
        assert FORM_916[key] == proto[key], key


def test_pilot916_cards_registered():
    """ラウンド834で登録後: converted にあり、rejects にない（2行とも）。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm26ex4-017" for r in rows)
    assert not any(r["id"] == "dm26ex4-sec019" for r in rows)
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = [c for c in conv["cards"] if c["id"] == "dm26ex4-017"]
    assert len(reg) == 1
    assert reg[0]["source"].get("aliases") == ["dm26ex4-sec019"]
