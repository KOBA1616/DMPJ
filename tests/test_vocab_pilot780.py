"""第780弾: gachinko イベント（ガチンコ・ジャッジの公開・勝敗）。

op gachinko が1回ごとに両プレイヤー分の {ev: gachinko, subject: 見せたカード,
player, result: win|lose} を発表する（効果解決後にまとめて）。
「ガチンコ・ジャッジでこのクリーチャーを見せた時」は when: {event: gachinko,
subject: self}（zone: deck の誘発）、「ガチンコ・ジャッジに勝った時」は
when: {event: gachinko, player: you, result: win} と書く。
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



PROTO_IDS = ["T1795", "T1796"]


def test_pilot780_proto_parse_and_schema():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)
    _schema_ok(PROTO_IDS)


def test_pilot780_revealed_trigger(rules_full):
    # 山札トップに誘発獣を置く: setup の deck 指定は山札に入る。順序は保証されないため
    # 誘発獣だけの山札に近づける（filler は T1796）
    e = setup(rules_full, {"hand": ["T1795"], "mana": ["T1795", "T1795"]},
              filler="T1796")
    hand0 = len(e.zlist("hand", 0))
    _drive(e, "play:T1795")
    _settle(e)
    # 呪文を唱えて手札-1、見せた誘発獣の誘発で+1
    assert len(e.zlist("hand", 0)) == hand0
