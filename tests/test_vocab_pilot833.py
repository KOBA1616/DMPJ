"""第833-835弾: be_untapped deny / breaks_mul / cast_unpaid。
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


PROTO_IDS = ["T1838"]


def test_pilot833_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot833_breaks_mul_and_be_untapped(rules_full):
    e = setup(rules_full, {"bz": ["T1838"]}, {"bz": ["T001"]})
    mine = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1838")
    opp = next(c for c in e.zlist("bz", 1) if e.s.cards[c].defn == "T001")
    # W・ブレイカー(2) x breaks_mul(2) = 4
    assert e.chars(mine)["breaks"] == 4
    # 相手クリーチャーは効果アンタップ不可、自分は可
    assert e.permits(opp, "be_untapped", by_player=1) is False
    assert e.permits(mine, "be_untapped", by_player=0) is True


def test_pilot835_cast_unpaid_turn_count(rules_full):
    e = setup(rules_full, {"bz": ["T1838"]})
    mine = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1838")
    env = {"you": 0, "self": e.s.ref(mine), "vars": {}}
    spec = {"turn_count": {"kind": "cast_unpaid", "owner": "opp"}}
    assert e.eval_expr(spec, env) == 0
    e.s.turn_counters.setdefault("cast_unpaid:1", []).append(mine)
    assert e.eval_expr(spec, env) == 1
