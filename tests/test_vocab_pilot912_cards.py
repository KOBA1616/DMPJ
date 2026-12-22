# -*- coding: utf-8 -*-
"""第912弾の実カード側: dmrp16-km1「勝熱百覇 モモキングReVo」。

次のラウンド830は FORM_912 をそのまま提出する（補完は text＋abilities のみ）。
partial のキリフダッシュ条項は銀行済み（via: kirifudash を付けて確立形に）。
alias の見込み: なし（partial の source.aliases は無く、real／real_akashic／
proto／converted に「モモキングReVo」の言及は rejects の本行のみ。ラウンド側で
提出前に照合すること）。stale 除去の見込み: なし。

条項:
- キリフダッシュ [fn08]（partial 銀行済み＋via）: zone: hand の attack_end
  誘発＋may＋play_self {cost: 8, civs: [fire, nature], via: kirifudash}。
  登録済み dmrp16-020／s04／011 と同形。
- 手札のチーム切札へのキリフダッシュ [fn02] 付与（第912弾の最小エンジン修正）:
  static affects {owner: you, zone: hand, filter: {types: [creature],
  race_has: チーム切札}}＋mod.gain［キリフダッシュ [fn02] の確立形］。
- キリフダReVo（ドリフト）: when {event: move, to: bz, subject: self,
  via: kirifudash} の誘発。効果は「山札の上2枚→マナ（charge、tapped。
  dmrp16-011 と同形）」「マナから3枚まで手札へ（reason: return、
  dm26sd1-q006 と同形）」「マナをすべてアンタップ（dm26ex3-dcr012 と同形）」。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot912 import TEXT_KM1, _grant_static, _kirifudash, _revo  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_912 = {
    "id": "dmrp16-km1", "name": "勝熱百覇 モモキングReVo",
    "types": ["creature"], "civs": ["fire", "nature"],
    "cost": 7, "power": 11000,
    "races": ["ヒーロー・ドラゴン", "ジョーカーズ", "チーム切札"],
    "mana": 1, "keywords": ["speed_attacker", "double_breaker"],
    "text": TEXT_KM1,
    "abilities": [_kirifudash(8), _grant_static(), _revo()],
    "source": {"official": "dmrp16-km1", "review": "pending",
               "notes": "第912弾の形。キリフダッシュ [fn08] は partial 銀行済み＋via。手札のチーム切札への [fn02] 付与は mod.gain の手札適用（第912弾）。キリフダReVo は via: kirifudash の出た時誘発（dmrp16-020 と同形）。"},
}

FORMS = {"dmrp16-km1": FORM_912}


def test_pilot912_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot912_cards_form_matches_json_schema():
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


def test_pilot912_cards_form_matches_proto():
    """提出形はプロト T2008 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T2008")
    assert FORM_912["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text"):
        assert FORM_912[key] == proto[key], key


def test_pilot912_cards_registered():
    """ラウンド830で登録後: converted にあり、rejects にない。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dmrp16-km1" for c in conv["cards"])
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmrp16-km1" for r in rows)
