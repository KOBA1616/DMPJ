"""第776弾: permissions enter_shield / enter_mana（シールド／マナに置けない）。

バトルゾーンからシールドゾーン／マナゾーンへの移動を、移動適用時に
permits(cid, "enter_shield" / "enter_mana") で止める。「バトルゾーンにある
クリーチャーは、シールドゾーンとマナゾーンに置けない」は static affects
{zone: bz, owner: any, filter: {types: [creature]}} / mod {deny: [enter_shield,
enter_mana]} と書く（逆方向「シールド／マナから出せない」は既存 enter_bz deny）。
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



PROTO_IDS = ["T1790"]


def test_pilot776_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot776_bz_creature_cannot_go_to_mana(rules_full):
    e = setup(rules_full, {"bz": ["T1790", "T001"]})
    _settle(e)
    c = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T001")
    e._push(e.ev_task([{"ev": "move", "subject": e.s.ref(c), "to": "mana",
                        "reason": "put"}]))
    for _ in range(30):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert e.s.cards[c].zone == "bz"


def test_pilot776_control_without_lock_moves(rules_full):
    # 対照: ロック獣がいなければマナへ置ける
    e = setup(rules_full, {"bz": ["T001"]})
    _settle(e)
    c = next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "T001")
    e._push(e.ev_task([{"ev": "move", "subject": e.s.ref(c), "to": "mana",
                        "reason": "put"}]))
    for _ in range(30):
        d = e.advance()
        if d is None or e.s.cards[c].zone == "mana":
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert e.s.cards[c].zone == "mana"
