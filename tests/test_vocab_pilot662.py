# -*- coding: utf-8 -*-
"""第662弾: dm22-029《冥界の手》（shuffle_own_shields）。

闇・コスト1の呪文:
「自分のシールドをすべて裏向きにし、シャッフルして並べる。」

要点（第662弾。エンジン変更あり）:
- 裏向き化は既存の ``op: flip_down``（select: shield／owner: you／count: all）。
- シールドのシャッフルは ``op: shuffle`` に ``zone`` 引数を追加した
  （省略時は従来どおり deck。第662弾のエンジン変更）:
  dmsim/base/opvocab.py（shuffle の OP_ARGS に zone: zone? を追加）、
  dmsim/engine/ops.py（@op の宣言と実装）、dmsim/engine/core.py
  （_shuffle(p, zone="deck") に一般化）、data/schema/card.schema.json
  （再生成。shuffle の差分のみ）、rust/dmcore/src/engine.rs
  （shuffle 分岐で zone を読む。cargo check 済み、maturin build
  --release --offline → wheel を --target /home/hatch/workspace/.pylibs
  へ pip install し dmcore available: True を確認）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1592 = {
    "id": "T1592", "name": "冥界の手型",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 1, "mana": 1,
    "text": "自分のシールドをすべて裏向きにし、シャッフルして並べる。",
    "spell": [
        {"op": "flip_down",
         "select": {"zone": "shield", "owner": "you", "count": "all"}},
        {"op": "shuffle", "zone": "shield"},
    ],
}

SHIELDS = ["T001", "T003", "T012", "T1065", "T532"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot662_parse_and_skeleton():
    d = find(PROTO, "T1592")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1592
    parse_card(d, TABLES)


def test_pilot662_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1592)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot662_invalid_forms():
    bad = copy.deepcopy(FORM_1592)
    bad["spell"][1]["zone"] = "narnia"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _shield_defns(e, p):
    return [e.s.cards[c].defn for c in e.zlist("shield", p)]


def _run(rules):
    e = setup(rules,
              {"hand": ["T1592"], "mana": ["T1065"], "shield": list(SHIELDS),
               "bz": ["T001"]},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    # 2枚を表向きにしておく（裏向き化の観測用。直接の face_up 設定は既存の慣例）
    for c in e.zlist("shield", 0)[:2]:
        e.s.cards[c].face_up = True
    before = _shield_defns(e, 0)
    assert before == list(reversed(SHIELDS)), before  # setup は指定を逆順に置く
    assert [e.s.cards[c].face_up for c in e.zlist("shield", 0)] == [True, True, False, False, False]
    st = {"cast": False, "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if not st["cast"] and "play:T1592" in keys:
                e.answer([keys.index("play:T1592")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 1:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and st["cast"] and not st["checked"]:
                # 唱えた直後の自分の攻撃決定で照合する
                assert all(not e.s.cards[c].face_up for c in e.zlist("shield", 0)), \
                    "表向きのシールドが残っている"
                after = _shield_defns(e, 0)
                assert sorted(after) == sorted(before), f"シールドの顔ぶれが変わった: {after}"
                assert after != before, f"シャッフルで並びが変わっていない: {after}"
                # 相手のシールドには触れていない
                assert _shield_defns(e, 1) == ["T001"] * 5
                st["checked"] = True
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_shields_flip_down_and_shuffle(rules):
    """自分のシールド5枚がすべて裏向きになり、並びがシャッフルされる（顔ぶれは不変）。"""
    st = _run(rules)
    assert st["cast"] and st["checked"]
