"""第769弾: permissions に be_tapped 行為＋deny 項目の by（行為の主体）。

「相手はこのクリーチャーをタップできない」は
static affects self / mod {deny: [{action: be_tapped, by: opp}]} と書く。
op tap は実行時に permits(cid, "be_tapped", by_player=効果の使用者) で除外する。
自分の効果によるタップ（by: you 側）は止めない。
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


PROTO_IDS = ["T1782"]


def test_pilot769_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot769_opp_tap_spell_does_not_tap(rules_full):
    # 相手（p1）の場に T1782。p0 がタップ呪文 T024 を唱えて選んでもタップされない
    e = setup(rules_full, {"hand": ["T024"], "mana": ["T024"]},
              {"bz": ["T1782"]})
    _drive(e, "play:T024")
    _settle(e)
    c = next(c for c in e.zlist("bz", 1) if e.s.cards[c].defn == "T1782")
    assert not e.s.cards[c].tapped


def test_pilot769_control_plain_creature_is_tapped(rules_full):
    # 対照: deny の無いクリーチャー T001 は同じ呪文でタップされる
    e = setup(rules_full, {"hand": ["T024"], "mana": ["T024"]},
              {"bz": ["T001"]})
    _drive(e, "play:T024")
    _settle(e)
    c = next(c for c in e.zlist("bz", 1) if e.s.cards[c].defn == "T001")
    assert e.s.cards[c].tapped
