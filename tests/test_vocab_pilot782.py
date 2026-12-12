"""第782弾: permissions mill（山札から墓地に置く行為の禁止）。

static affects {zone: deck, owner: opp} / mod {deny: [mill]} で
「相手は自身の山札からカードを墓地に置くことはできない」を表す。
山札→墓地の移動を移動適用時に止める。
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



PROTO_IDS = ["T1799"]


def _drive_pass(e, n=30):
    for _ in range(n):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))


def test_pilot782_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot782_opp_mill_blocked(rules_full):
    e = setup(rules_full, {"bz": ["T1799"]})
    _settle(e)
    top = e.zlist("deck", 1)[0]
    e._push(e.ev_task([{"ev": "move", "subject": e.s.ref(top), "to": "graveyard",
                        "reason": "put"}]))
    _drive_pass(e)
    assert e.s.cards[top].zone != "graveyard"


def test_pilot782_control_own_mill_ok(rules_full):
    # 対照: 自分の山札からは墓地に置ける
    e = setup(rules_full, {"bz": ["T1799"]})
    _settle(e)
    top = e.zlist("deck", 0)[0]
    e._push(e.ev_task([{"ev": "move", "subject": e.s.ref(top), "to": "graveyard",
                        "reason": "put"}]))
    _drive_pass(e)
    assert e.s.cards[top].zone == "graveyard"
