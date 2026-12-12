"""第783弾: kind state の効果拡張（状態条件の自己破壊等）。

kind: state は従来 if＋win/lose 専用だったが、effect に通常の op 列も書ける。
条件を満たしたら状況起因処理として effect を実行する。
「自分のマナゾーンに水のカードがなければ、このクリーチャーを破壊する」用。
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



PROTO_IDS = ["T1800"]


def test_pilot783_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot783_destroyed_without_water_mana(rules_full):
    e = setup(rules_full, {"bz": ["T1800"], "mana": ["T1800"]})
    for _ in range(100):
        d = e.advance()
        if d is None or not any(e.s.cards[c].defn == "T1800" for c in e.bz_tops(0)):
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert not any(e.s.cards[c].defn == "T1800" for c in e.bz_tops(0))
    assert any(e.s.cards[c].defn == "T1800" for c in e.zlist("graveyard", 0))


def test_pilot783_control_with_water_mana(rules_full):
    # 対照: 水のマナ（T1785 は水文明）があれば破壊されない
    e = setup(rules_full, {"bz": ["T1800"], "mana": ["T1785"]})
    _settle(e)
    assert any(e.s.cards[c].defn == "T1800" for c in e.bz_tops(0))
