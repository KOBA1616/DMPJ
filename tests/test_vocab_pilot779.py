"""第779弾: mod attack_cost（攻撃時の支払いゲート）。

static affects self / mod {attack_cost: {kind: sacrifice|discard|tap_others,
count: N, filter: {...}}}。「〜しなければ、このクリーチャーは攻撃できない」用。
支払えない時は攻撃選択肢自体が出ず、宣言時に支払い先を選ぶ。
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



PROTO_IDS = ["T1794"]


def test_pilot779_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot779_attack_pays_sacrifice(rules_full):
    e = setup(rules_full, {"bz": ["T1794", "T001"]})
    attacked = False
    for _ in range(400):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 and "attack:T1794:player" in keys:
            e.answer([keys.index("attack:T1794:player")])
            attacked = True
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and any(e.s.cards[c].defn == "T001" for c in e.zlist("graveyard", 0)):
            break
    assert attacked
    assert any(e.s.cards[c].defn == "T001" for c in e.zlist("graveyard", 0))


def test_pilot779_no_payment_no_attack_option(rules_full):
    # 対照: 生け贄がいなければ攻撃選択肢が出ない
    e = setup(rules_full, {"bz": ["T1794"]})
    for _ in range(50):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        assert not any(k.startswith("attack:T1794") for k in keys)
        if d["kind"] in ("attack", "main") and d["player"] == 0:
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
