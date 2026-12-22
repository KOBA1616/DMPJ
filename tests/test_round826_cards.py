# -*- coding: utf-8 -*-
"""ラウンド826の実カード側: dmex19-m37「オラマッハ・ザ・ジョニー」。

第908弾（spell_counter）の FORM_908 をそのまま提出（補完は text＋abilities
のみ）。alias なし、stale クリーンアップなし。
対象 id が converted に存在することだけを表明し、グローバル件数の
exact assert は書かない（登録のたびに変わるため）。
"""
import json
import pathlib

import yaml

from tests._conv_cache import all_cards
from tests.test_vocab_pilot908_cards import FORM_908

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"


def test_round826_cards_registered():
    """ラウンド826で登録済み: converted に1件あり、rejects には無い。"""
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    found = [c for c in conv["cards"] if c["id"] == "dmex19-m37"]
    assert len(found) == 1
    assert found[0]["name"] == "オラマッハ・ザ・ジョニー"
    assert found[0]["abilities"] == FORM_908["abilities"]
    assert found[0]["text"] == FORM_908["text"]
    assert found[0].get("keywords") == ["triple_breaker"]
    assert "aliases" not in found[0]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex19-m37" for r in rows)
