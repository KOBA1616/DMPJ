"""第792弾: entered_prev_own_turn フィルタ＋op may_pay_mana（維持コスト）。

「自分のターンのはじめに、この前の自分のターンに出ていれば、[1]を支払ってもよい。
そうしなければ破壊する」を trigger turn_start＋if entered_prev_own_turn＋
may_pay_mana {cost: 1, else: destroy self} で表す。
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



PROTO_IDS = ["T1810"]


def test_pilot792_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot792_filter_and_pay(rules_full):
    e = setup(rules_full, {"bz": ["T1810"], "mana": ["T001"]})
    _settle(e)
    cid = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T1810")
    # 前の自分のターンに出たことにする
    e.s.turn = 5
    e.s.cards[cid].entered_turn = 3
    assert e.filter_match(cid, {"entered_prev_own_turn": True})
    assert not e.filter_match(cid, {"entered_prev_own_turn": False})
    # may_pay_mana: 支払いを拒否すると破壊される
    e.s.tasks.append(e._child([{"op": "may_pay_mana", "cost": 1,
                                "else": [{"op": "move", "select": {"ref": "self"}, "to": "graveyard", "reason": "destroy"}]}],
                               {"you": 0, "self": e.s.ref(cid), "vars": {}}))
    for _ in range(50):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "no" in keys:
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert e.s.cards[cid].zone == "graveyard"
