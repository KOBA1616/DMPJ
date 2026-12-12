"""第847弾: sac_reduce_used イベント。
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


PROTO_IDS = ["T1849", "T1850"]


def test_pilot847_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def _play(e, pid, done, limit=400):
    for _ in range(limit):
        if done():
            return True
        d = e.advance()
        if d is None:
            return done()
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and f"play:{pid}" in keys:
            e.answer([keys.index(f"play:{pid}")]); continue
        if d["kind"] == "choose_cards" and "reduce" in keys:
            e.answer([keys.index("reduce")]); continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("play did not finish")


def test_pilot847_sac_reduce_used(rules_full):
    e = setup(rules_full, {"bz": ["T1849"], "hand": ["T1850"],
                           "mana": ["T1850", "T1850", "T1850", "T1850", "T1850"]}, {})
    for _ in range(400):
        tgt = next((c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1850"), None)
        if tgt is not None and "speed_attacker" in e.chars(tgt)["keywords"]:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1850" in keys:
            e.answer([keys.index("play:T1850")])
        elif d["kind"] == "choose_cards" and any("T1849" in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys) if "T1849" in k)])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    tgt = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1850")
    assert "speed_attacker" in e.chars(tgt)["keywords"]
    assert any(e.s.cards[c].defn == "T1849" for c in e.zlist("graveyard", 0))
