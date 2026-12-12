"""第778弾: mod choice_replacement（相手の選択を肩代わり）。

static affects self / mod {choice_replacement: {zone: bz}}（または {filter: {...}}）
で、相手が範囲内のカードを選ぶ時、かわりに持ち主が選ぶ。if で条件も付けられる
（鬼タイム形）。選択の諮問先（chooser）を差し替えるだけで、候補集合は変わらない。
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



PROTO_IDS = ["T1793"]


def test_pilot778_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot778_chooser_replaced(rules_full):
    # p0 の場に肩代わり獣。p1 が効果で bz のカードを選ぶ場面を select で直接確認
    e = setup(rules_full, {"bz": ["T1793", "T001"]}, {"bz": ["T001"]})
    _settle(e)
    # 相手(p1)が chooser の選択: 決定は p0 に出るはず
    t = {"t": "test"}
    env = {"you": 1, "vars": {}}
    sel = {"zone": "bz", "owner": "any", "filter": {"types": ["creature"]},
           "count": 1, "chooser": "you"}
    picked, d = e.select(t, sel, env)
    assert d is not None
    assert d["player"] == 0


def test_pilot778_control_without_replacement(rules_full):
    # 対照: 肩代わり獣がいなければ決定は相手(p1)に出る
    e = setup(rules_full, {"bz": ["T001"]}, {"bz": ["T001"]})
    _settle(e)
    t = {"t": "test"}
    env = {"you": 1, "vars": {}}
    sel = {"zone": "bz", "owner": "any", "filter": {"types": ["creature"]},
           "count": 1, "chooser": "you"}
    picked, d = e.select(t, sel, env)
    assert d is not None
    assert d["player"] == 1
