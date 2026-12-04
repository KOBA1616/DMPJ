import json
from pathlib import Path

from dmsim.base.jsonl import append_jsonl, iter_jsonl, read_jsonl, write_jsonl

ROOT = Path(__file__).resolve().parent.parent


def test_roundtrip_append_blank_lines(tmp_path):
    p = tmp_path / "a" / "x.jsonl"
    assert read_jsonl(p) == []
    write_jsonl(p, [{"a": "日本語"}, [1, 2]])
    append_jsonl(p, [{"b": 3}])
    assert "日本語" in p.read_text(encoding="utf-8")
    p.write_text(p.read_text(encoding="utf-8") + "\n\n", encoding="utf-8")
    assert list(iter_jsonl(p)) == [{"a": "日本語"}, [1, 2], {"b": 3}]


def test_no_adhoc_card_raw_readers():
    # カード原文(raw)の JSONL 読み込みは窓口経由（個別に json.loads(line) しない）
    for f in ["dmsim/cards/canonical.py", "dmsim/devserver.py", "tools/sync_cards.py", "tools/report_gaps.py"]:
        assert "dmsim.base.jsonl" in (ROOT / f).read_text(encoding="utf-8")
