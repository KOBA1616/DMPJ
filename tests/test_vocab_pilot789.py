"""第789弾: generate_from_graveyard＋cast_from_graveyard の resolve_to。

墓地のタマシード等を実行する許可 generate_from_graveyard を追加し、
cast_from_graveyard の allow 項目に resolve_to: graveyard を付けると
唱えた後も墓地へ置かれる（山札下送りなし）。
「呪文またはタマシードを1枚、自分の墓地から選ぶ。このターン中、そのカードを
使ってもよい」は choose＋modify allow 2種＋duration end_of_turn で表す。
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



PROTO_IDS = ["T1806", "T1807"]


def test_pilot789_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot789_grave_spell_usable(rules_full):
    e = setup(rules_full, {"hand": ["T1806"], "mana": ["T1806", "T1806", "T1807"],
                           "graveyard": ["T1807"]})
    _drive(e, "play:T1806")
    _settle(e)
    # 墓地のナイト呪文が play 選択肢に出る
    for _ in range(100):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            assert any(k.startswith("play:T1807") for k in keys), keys
            return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("main not reached")
