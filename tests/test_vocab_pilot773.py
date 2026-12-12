"""第773弾: filter castle（城であるカード）。

定義に castle_link 能力を持つか g_castle 型かで判定する（要塞化の有無ではない）。
「自分の城をシールドゾーンに置いた時」は古典の城が実行でバトルゾーンに出て
castle_link で要塞化する現行形に合わせ、when: {event: move, subject: {owner: you,
filter: {castle: true}}, to: bz} と書く。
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



PROTO_IDS = ["T1787", "T1788"]


def test_pilot773_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot773_castle_placed_trigger_draws(rules_full):
    e = setup(rules_full, {"bz": ["T1788"], "hand": ["T1787"], "mana": ["T1787", "T1787"]})
    hand0 = len(e.zlist("hand", 0))
    _drive(e, "play:T1787")
    _settle(e)
    # 城を出して手札-1、誘発で+1（誘発しなければ hand0-1）
    assert len(e.zlist("hand", 0)) == hand0


def test_pilot773_control_non_castle_no_draw(rules_full):
    # 対照: 城でないフィールド T1785 を出しても誘発しない
    e = setup(rules_full, {"bz": ["T1788"], "hand": ["T1785"], "mana": ["T1785", "T1785"]})
    hand0 = len(e.zlist("hand", 0))
    _drive(e, "play:T1785")
    _settle(e)
    assert len(e.zlist("hand", 0)) == hand0 - 1
