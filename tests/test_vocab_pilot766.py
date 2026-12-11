"""第766弾: 常在型 no_extra_turn（「誰も／相手はターンを追加できない」）。

- 形は no_lose（第188弾）と同型の常在型キー。true = 誰も追加できない、
  {player: opp} = 持ち主の相手だけ追加できない。
- 判定は op extra_turn の追加時点（events._extra_turn_blocked が両プレイヤーの
  バトルゾーンの常在型を走査し、if があれば評価する）。禁じられていれば
  追加ターンは積まれない。既に積まれた追加ターンは取り消さない。
"""
import copy
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DMSIM_SKIP_CONVERTED", "0")   # full rules で読む

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

PROTO_IDS = [f"T{i}" for i in range(1773, 1777)]
TABLES = load_tables()


@pytest.fixture(scope="module")
def rules766():
    return full_rules()


def _find(defn):
    c = proto_card(defn)
    if c is None:
        raise KeyError(defn)
    return c


def _cast(e, key):
    """メイン決定で key のカードを唱え、解決後の決定で止める。"""
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and key in keys:
            e.answer([keys.index(key)])
            return e.advance()
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{key} not offered")


def test_pilot766_proto_parse():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)


def test_pilot766_bad_value_rejected():
    bad = copy.deepcopy(_find("T1773"))
    bad["abilities"][0]["no_extra_turn"] = { "player": "you"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(_find("T1773"))
    bad2["abilities"][0]["kind"] = "trigger"
    bad2["abilities"][0]["when"] = {"event": "turn_start"}
    bad2["abilities"][0]["effect"] = [{"op": "draw", "count": 1}]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot766_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib

    schema = json.loads((pathlib.Path(__file__).resolve().parent.parent
                         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for did in PROTO_IDS:
        errs = list(v.iter_errors(_find(did)))
        assert not errs, (did, [str(e) for e in errs])


def _next_charge_player(e):
    for _ in range(300):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge":
            return d["player"]
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("charge not reached")


def test_pilot766_control_without_lord(rules766):
    e = setup(rules766, {"hand": ["T1775"], "mana": ["T1775", "T1775"]})
    assert not e._extra_turn_blocked(0)
    _cast(e, "play:T1775")
    # 対照: 追加ターンが積まれ、次のチャージは再び自分（追加ターン）
    assert _next_charge_player(e) == 0


def test_pilot766_no_one_can_add(rules766):
    e = setup(rules766, {"bz": ["T1773"], "hand": ["T1775"],
                         "mana": ["T1775", "T1775"]})
    assert e._extra_turn_blocked(0)        # 自分も追加できない
    assert e._extra_turn_blocked(1)        # 相手も追加できない
    _cast(e, "play:T1775")
    assert _next_charge_player(e) == 1     # 追加ターンは積まれず相手のターンへ


def test_pilot766_opp_only(rules766):
    e = setup(rules766, {"bz": ["T1774"], "hand": ["T1776"],
                         "mana": ["T1775", "T1775"]})
    assert not e._extra_turn_blocked(0)    # 自分は追加できる
    assert e._extra_turn_blocked(1)        # 相手は追加できない
    _cast(e, "play:T1776")                 # 相手に追加ターンを与える呪文
    assert _next_charge_player(e) == 1     # 積まれず通常どおり相手のターン
