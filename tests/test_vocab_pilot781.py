"""第781弾: mod ignore_keywords [breaker]（ブレイカー能力を無視する）。

常在型がバトルゾーンにある間、全クリーチャーのブレイカー族によるブレイク数を
既定の1に戻し、ブレイカー系キーワード印も外す（breaks_add の相対加算は残す）。
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DMSIM_SKIP_CONVERTED", "0")

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()


@pytest.fixture(scope="module")
def rules_full():
    return full_rules()


def _find(defn):
    c = proto_card(defn)
    if c is None:
        raise KeyError(defn)
    return c


def _schema_ok(ids):
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    schema = json.loads((Path(__file__).resolve().parent.parent
                         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for did in ids:
        errs = list(v.iter_errors(_find(did)))
        assert not errs, (did, [str(e) for e in errs])


def _drive(e, want_key=None, player=0, limit=400):
    """want_key をメインで選ぶまで進め、選んだら解決後の決定で止める。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if want_key and d["kind"] == "main" and d["player"] == player and want_key in keys:
            e.answer([keys.index(want_key)])
            return e.advance()
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{want_key} not offered")


def _settle(e, limit=200):
    for _ in range(limit):
        d = e.advance()
        if d is None or d["kind"] in ("main", "attack", "charge"):
            return d
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return None



PROTO_IDS = ["T1797", "T1798"]


def test_pilot781_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot781_breaker_ignored(rules_full):
    e = setup(rules_full, {"bz": ["T1797", "T1798"]})
    _settle(e)
    c = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T1798")
    assert e.chars_ro(c)["breaks"] == 1
    assert "double_breaker" not in e.chars_ro(c)["keywords"]


def test_pilot781_control_without_ignore(rules_full):
    e = setup(rules_full, {"bz": ["T1798"]})
    _settle(e)
    c = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T1798")
    assert e.chars_ro(c)["breaks"] == 2
