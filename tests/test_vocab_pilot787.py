"""第787弾: must_attack_creature {filter}（攻撃先フィルタの強制）。

「このクリーチャーが攻撃する時、可能ならパワー2222以下のクリーチャーを攻撃する」用。
合法な攻撃先にフィルタ一致があれば攻撃先をそれらに限る（プレイヤー攻撃も不可）。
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



PROTO_IDS = ["T1804"]


def test_pilot787_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot787_attack_options_filtered(rules_full):
    # 相手にパワー2000(T1801)と6000(T1798)をタップ状態で置く
    e = setup(rules_full, {"bz": ["T1804"]}, {"bz": ["T1801", "T1798"]})
    for c in e.bz_tops(1):
        e.s.mut_card(c).tapped = True
    for _ in range(100):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            atk = [k for k in keys if k.startswith("attack:T1804")]
            assert atk == ["attack:T1804:T1801"], atk
            return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("attack decision not reached")
