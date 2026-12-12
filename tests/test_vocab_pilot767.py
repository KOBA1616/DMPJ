"""第767弾: フィルタ power_mod（パワーの剰余。「パワーの最後の三桁が500」用）。

- 形は {mod: 1000, eq: 500}。現在のパワー（常在修整込み）で判定する。
- Rust 側 filter_ok にも同じ判定を追加した。
"""
import copy
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DMSIM_SKIP_CONVERTED", "0")

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

PROTO_IDS = ["T1777", "T1778", "T1779"]
TABLES = load_tables()


@pytest.fixture(scope="module")
def rules767():
    return full_rules()


def _find(defn):
    c = proto_card(defn)
    if c is None:
        raise KeyError(defn)
    return c


def _cid(e, defn, player=0):
    for c in e.zlist("bz", player):
        if e.s.cards[c].defn == defn:
            return c
    raise KeyError(defn)


def test_pilot767_proto_parse():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)


def test_pilot767_bad_value_rejected():
    bad = copy.deepcopy(_find("T1779"))
    bad["abilities"][0]["affects"]["filter"]["power_mod"] = {"mod": 1000, "eq": 1000}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot767_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib

    schema = json.loads((pathlib.Path(__file__).resolve().parent.parent
                         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for did in PROTO_IDS:
        errs = list(v.iter_errors(_find(did)))
        assert not errs, (did, [str(e) for e in errs])


def test_pilot767_power_mod_filter(rules767):
    e = setup(rules767, {"bz": ["T1777", "T1778", "T1779"]})
    a = _cid(e, "T1777")   # パワー2500: 下三桁500
    b = _cid(e, "T1778")   # パワー2000: 下三桁000
    assert e.chars(a)["win_all_battles"]
    assert not e.chars(b)["win_all_battles"]


def test_pilot767_control_without_lord(rules767):
    e = setup(rules767, {"bz": ["T1777", "T1778"]})
    assert not e.chars(_cid(e, "T1777"))["win_all_battles"]
