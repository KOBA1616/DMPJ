# -*- coding: utf-8 -*-
"""第917弾の実カード側: dmrp16-008「夢幻の無」。

次のラウンド835は FORM_917 をそのまま提出する（補完は text＋abilities のみ。
partial は null）。infinite_cost はドリフト（cost 999）。ムゲンクライム ４は
ドリフト（mugen_climb {tap: 4, cost: 4, civs: [water, darkness]}）。
「相手は次の自身のターンをとばしてもよい。そうしなければ」は新 op skip_turn
＋既存 may {player: opp, else}。「相手はそれらを好きな順序で山札の下に置く」
は新キー move order_by: opp＋セレクタ ref のリスト形。「この呪文を唱えた後、
墓地のかわりに山札の下に置く」は新面項目 resolve_position: bottom＋
resolve_to: deck。「水または闇のクリーチャーを手札または墓地から出す」は
may＋play_free（zone リスト）。

alias の見込み: なし（同名の別版は real.yaml／real_akashic.yaml／converted／
proto／main のどこにも無い。提出前に再照合すること）。
infinite_cost＋opponent_order_deck_bottom＋spell_resolve_to_deck_bottom 家族は
dmrp16-008 の1件で解消見込み。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot917 import TEXT_917, _mugen_no_spell  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM_917 = {
    "id": "dmrp16-008", "name": "夢幻の無",
    "types": ["spell"], "civs": ["water", "darkness"],
    "cost": 999, "mana": 1, "races": ["チーム零"],
    "mugen_climb": {"tap": 4, "cost": 4, "civs": ["water", "darkness"]},
    "resolve_to": "deck", "resolve_position": "bottom",
    "text": TEXT_917, "spell": _mugen_no_spell(),
    "source": {"official": "dmrp16-008", "review": "pending",
               "notes": "第917弾の形。∞コストはドリフト（cost 999）。ムゲンクライム ４はドリフト（mugen_climb {tap: 4, cost: 4, civs: [water, darkness]}）。「相手は次の自身のターンをとばしてもよい。そうしなければ」は新 op skip_turn＋既存 may {player: opp, else}。「相手はそれらを好きな順序で山札の下に置く」は新キー move order_by: opp＋セレクタ ref のリスト形。「この呪文を唱えた後、墓地のかわりに山札の下に置く」は新面項目 resolve_position: bottom＋resolve_to: deck。「水または闇のクリーチャーを手札または墓地から出す」は may＋play_free（zone リスト）。"},
}


def test_pilot917_cards_parse():
    assert parse_card(copy.deepcopy(FORM_917), TABLES) is not None


def test_pilot917_cards_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_917)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot917_cards_form_matches_proto():
    """提出形はプロト T2037 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T2037")
    assert FORM_917["spell"] == proto["spell"]
    for key in ("types", "civs", "cost", "mana", "races",
                "mugen_climb", "resolve_to", "resolve_position", "text"):
        assert FORM_917[key] == proto[key], key


def test_pilot917_cards_registered():
    """ラウンド835後: converted にあり、rejects にない。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmrp16-008" for r in rows)
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dmrp16-008" for c in conv["cards"])
