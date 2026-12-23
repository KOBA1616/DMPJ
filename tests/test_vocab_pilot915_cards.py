# -*- coding: utf-8 -*-
"""第915弾の実カード側: dm24ex2-cho004「MAX-Gジョラゴン」。

次のラウンド833は FORM_915 をそのまま提出する（補完は text＋abilities のみ）。
partial の S-MAX lose 置換と s_max: true はそのまま。召喚時／ターン開始時の
ドロー＋手札からマナ置きは partial のまま（mana_put／discard はマクロで move
形に展開される）。置いたカードへの copy_abilities 付与が第915弾の新 op。
move に as: placed を付けて、置いた後の参照（移動後の [cid, gen+1]）を
copy_abilities の select に渡す（400.8 で移動前の参照は死ぬ）。

alias の見込み: dm24rp3-sp1／dmrp22-1b／dmrp22-km1（partial の source.aliases
記載。提出前に照合すること）。stale 除去の見込み: なし。
copy_abilities 家族は dm24ex2-cho004 の1件で解消見込み。dmr03-008 の
copy_abilities 行は残る（常在型の取得は別形＋「q」能力の文面欠落）。

条項:
- S-MAX進化（partial 銀行済み）: s_max: true＋lose 置換（自分がゲームに負ける
  時、かわりにこのクリーチャーを破壊するか、手札から《MAX-Gジョラゴン》を
  １枚捨てる）。
- 召喚時／ターン開始時（partial 銀行済み＋付与を追加）: draw 1 → 手札から
  1枚選ぶ → mana_put（as: placed）→ copy_abilities {select: {ref: placed,
  filter: {any_of: [ジョーカーズ×creature／tamaseed、レクスターズ×
  creature／tamaseed]}}, duration: until_next_opp_turn_end}。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot915 import TEXT_MAXG, _maxg_abilities  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_915 = {
    "id": "dm24ex2-cho004", "name": "MAX-Gジョラゴン",
    "types": ["creature", "evolution"], "civs": ["nature"],
    "cost": 6, "power": 11000,
    "races": ["マスター・ドラゴン", "ジョーカーズ", "レクスターズ"],
    "mana": 1, "s_max": True, "keywords": ["double_breaker"],
    "text": TEXT_MAXG, "abilities": _maxg_abilities(),
    "source": {"official": "dm24ex2-cho004", "review": "pending",
               "notes": "第915弾の形。S-MAX進化は s_max: true＋第43弾の標準形。召喚時／ターン開始時のドロー＋手札からマナ置きは partial のまま。置いたカードの能力をすべて得る部分は新 op copy_abilities（duration: until_next_opp_turn_end）。move に as: placed を付けて置いた後の参照を渡す。"},
}

FORMS = {"dm24ex2-cho004": FORM_915}


def test_pilot915_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot915_cards_form_matches_json_schema():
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


def test_pilot915_cards_form_matches_proto():
    """提出形はプロト T2021 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T2021")
    assert FORM_915["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text", "s_max"):
        assert FORM_915[key] == proto[key], key


def test_pilot915_cards_registered():
    """ラウンド833で登録後: converted にあり、rejects にない。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm24ex2-cho004" for r in rows)
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = [c for c in conv["cards"] if c["id"] == "dm24ex2-cho004"]
    assert len(reg) == 1
    assert reg[0]["source"].get("aliases") == [
        "dm24rp3-sp1", "dmrp22-1b", "dmrp22-km1"]
