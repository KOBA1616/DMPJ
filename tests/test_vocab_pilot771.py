"""第771弾: t2_field 型（T2フィールド）。

types: [field, t2_field] と併記する。D2フィールド（第151弾）と同じく
両プレイヤー合わせて1枚までで、新しい T2 が出たら先の T2 は持ち主の
墓地へ置かれる。D2 と T2 は別グループで共存できる。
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


PROTO_IDS = ["T1785"]


def test_pilot771_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot771_second_t2_replaces_first(rules_full):
    # 相手の場に T2 がある状態で自分の T2 を出すと、相手の T2 が墓地へ
    e = setup(rules_full, {"hand": ["T1785"], "mana": ["T1785", "T1785"]},
              {"bz": ["T1785"]})
    _drive(e, "play:T1785")
    _settle(e)
    assert any(e.s.cards[c].defn == "T1785" for c in e.bz_tops(0))
    assert not any(e.s.cards[c].defn == "T1785" for c in e.bz_tops(1))
    assert any(e.s.cards[c].defn == "T1785" for c in e.zlist("graveyard", 1))
