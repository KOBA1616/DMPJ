"""第770弾: cross イベント（クロスした時）。

通常クロス（turn の cross タスク、支払い／無料とも）と効果クロス
（op cross_free）の両方で {ev: cross, subject: ギア, target: クリーチャー}
を発表する。「このクリーチャーにクロスギアをクロスする時」は
when: {event: cross, target: self} と書く。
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


PROTO_IDS = ["T1783", "T1784"]


def test_pilot770_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot770_cross_trigger_draws(rules_full):
    # 場に誘発獣 T1783 とギア T1784、マナ1枚（自然）で通常クロス
    e = setup(rules_full, {"bz": ["T1783", "T1784"], "mana": ["T1784"]})
    hand0 = len(e.zlist("hand", 0))
    _drive(e, "cross:T1784:T1783")
    _settle(e)
    gear = next(c for c in e.zlist("bz", 0) if e.s.cards[c].defn == "T1784")
    assert e.s.cards[gear].crossed is not None
    # cross 誘発で1枚引く（誘発しなければ hand0 のまま）
    assert len(e.zlist("hand", 0)) == hand0 + 1


def test_pilot770_control_cross_other_no_draw(rules_full):
    # 対照: 別のクリーチャーにクロスしても誘発しない
    e = setup(rules_full, {"bz": ["T1783", "T001", "T1784"], "mana": ["T1784"]})
    hand0 = len(e.zlist("hand", 0))
    _drive(e, "cross:T1784:T001")
    _settle(e)
    assert len(e.zlist("hand", 0)) == hand0
