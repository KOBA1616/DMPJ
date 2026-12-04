"""語彙パイロット第522弾: enters_replacement
（出場の置換その2、pure 2件）。

第520弾で kind: replace の確立形が分かった出場の置換の
残り2件。不足していたのは when の出発ゾーンの否定:

- BRELLA型: 「手札以外のどこからでも出る時」。
  when に from の否定が無かった（not_reason は理由の否定
  で、出発ゾーンは言えない）。本弾で when に `not_from`
  を追加する（defs 検証＋schema.py の when プロパティ＋
  card.schema.json 再生成＋events._match_when の照合。
  not_reason と対の形）。第2能力「コスト4以下の呪文の
  効果によって選べない」は deny be_chosen の辞書形
  {action: be_chosen, other: {types: [spell],
  cost_le: 4}} の先例（dmsp02-011、第200弾）で表せる。
- グラッサ型: 「相手のターン中に、召喚以外の方法で
  出る時、かわりに超次元ゾーンに置く」は
  not_reason: summon＋if {is_turn: opp}＋instead の
  move to: hyper で表せる（置換側は新規語彙なし）。
  ただし実カードの第3能力（破壊された時、超次元
  ゾーンからウエポンを出す）はウエポン／装備の語彙が
  無く（dragheart_equip 家族が未解消）、本弾の proto
  は置換の型だけを切り出す。実カードは差し戻し。

proto:
- T1398（BRELLA型）
- T1399（グラッサ型）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

FORM_1398 = {
    "id": "T1398", "name": "BRELLA型",
    "types": ["creature"], "civs": ["fire"], "cost": 3,
    "power": 4000, "races": ["ビートジョッキー", "チームボンバー"],
    "mana": 1,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "bz", "not_from": "hand",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"],
                                         "cost_le": 4}}},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "graveyard", "reason": "put"}]},
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_chosen",
              "other": {"types": ["spell"], "cost_le": 4}}]}},
    ],
    "text": ("相手のコスト４以下のクリーチャーが、手札以外のどこからでも出る時、"
             "相手はかわりにそのクリーチャーを墓地に置く。\n"
             "コスト４以下の呪文の効果によって、相手がクリーチャーを選ぶ時、"
             "このクリーチャーは選べない。"),
}

FORM_1399 = {
    "id": "T1399", "name": "グラッサ型",
    "types": ["creature"], "civs": ["light", "fire"], "cost": 5,
    "power": 5000, "races": ["ヒューマノイド爆", "チルドレン", "ドラグナー"],
    "mana": 1,
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "filter": {"types": ["creature"]}},
         "mod": {"grant": ["speed_attacker"]}},
        {"kind": "replace",
         "when": {"event": "move", "to": "bz", "not_reason": "summon",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "if": {"is_turn": "opp"},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "hyper", "reason": "put"}]},
    ],
    "text": ("自分のクリーチャーすべてに「スピードアタッカー」を与える。\n"
             "相手のターン中に、相手のクリーチャーが召喚以外の方法で出る時、"
             "相手はかわりにそのクリーチャーを超次元ゾーンに置く。"),
}


def test_parse_and_skeleton_1398():
    d = find(PROTO, "T1398")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1398


def test_parse_and_skeleton_1399():
    d = find(PROTO, "T1399")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1399


def test_pilot522_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1398, FORM_1399):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot522_invalid_forms():
    bad = copy.deepcopy(FORM_1398)
    bad["abilities"][0]["when"]["not_from"] = "nowhere"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1398)
    bad["abilities"][0]["when"]["not_from"] = ["hand", "nowhere"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _zone_has(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn
               and (zone != "bz" or e.s.cards[c].controller == p)
               for c in e.zlist(zone, p))


def _drive(e, plan, limit=600):
    """plan: {play: defn, put: defn（choose_cards で選ぶ札）,
    stop: callable, yes: bool（yes_no への答え）}"""
    for _ in range(limit):
        if plan.get("stop") and plan["stop"](e):
            return
        if e.s.result is not None:
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and plan.get("play") \
                and f"play:{plan['play']}" in keys:
            e.answer([keys.index(f"play:{plan['play']}")])
        elif kind == "choose_replacement":
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("replace:")), None)
            e.answer([hit] if hit is not None else [0])
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if plan.get("put")
                        and e.s.cards[o["cid"]].defn == plan["put"]), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            want = "yes" if plan.get("yes") else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def test_brella_replaces_revive_from_graveyard(rules):
    """相手が墓地から出したコスト4以下は、かわりに墓地に
    置かれる（場に出ない）。"""
    e = setup(rules,
              {"bz": ["T1398"]},
              {"hand": ["T539"], "graveyard": ["T001"],
               "mana": ["T001", "T001"]})
    _drive(e, {"play": "T539", "put": "T001", "yes": True,
               "stop": lambda e: e.s.turn >= 3})
    assert _zone_has(e, "graveyard", 1, "T001")
    assert not _zone_has(e, "bz", 1, "T001")


def test_brella_hand_put_not_replaced(rules):
    """対照: 手札から出す（reason: put でも）置換されない。
    not_from: hand の切り分け。"""
    e = setup(rules,
              {"bz": ["T1398"]},
              {"hand": ["T102", "T004"],
               "mana": ["T706", "T001", "T001"]})
    _drive(e, {"play": "T102", "put": "T004",
               "stop": lambda e: _zone_has(e, "bz", 1, "T004")})
    assert _zone_has(e, "bz", 1, "T004")
    assert not _zone_has(e, "graveyard", 1, "T004")


def test_brella_big_revive_not_replaced(rules):
    """対照: コスト5以上は墓地から出しても置換されない。"""
    e = setup(rules,
              {"bz": ["T1398"]},
              {"hand": ["T539"], "graveyard": ["T1113"],
               "mana": ["T001", "T001"]})
    _drive(e, {"play": "T539", "put": "T1113", "yes": True,
               "stop": lambda e: _zone_has(e, "bz", 1, "T1113")})
    assert _zone_has(e, "bz", 1, "T1113")


def test_grassa_replaces_opp_turn_put(rules):
    """相手ターン中の、召喚以外の方法での出場は、かわりに
    超次元ゾーンに置かれる。"""
    e = setup(rules,
              {"bz": ["T1399"]},
              {"hand": ["T102", "T004"],
               "mana": ["T706", "T001", "T001"]})
    _drive(e, {"play": "T102", "put": "T004",
               "stop": lambda e: _zone_has(e, "hyper", 1, "T004")})
    assert _zone_has(e, "hyper", 1, "T004")
    assert not _zone_has(e, "bz", 1, "T004")


def test_grassa_own_turn_put_not_replaced(rules):
    """対照: 自分のターン中の出場は置換されない
    （if {is_turn: opp}）。"""
    e = setup(rules,
              {"bz": ["T1399"], "hand": ["T102", "T001"],
               "mana": ["T706", "T001", "T001"]},
              {"bz": ["T001"]})
    _drive(e, {"play": "T102", "put": "T001",
               "stop": lambda e: _zone_has(e, "bz", 0, "T001")})
    assert _zone_has(e, "bz", 0, "T001")
    assert not _zone_has(e, "hyper", 0, "T001")


def test_grassa_summon_not_replaced(rules):
    """対照: 相手ターン中でも通常召喚は置換されない
    （not_reason: summon）。"""
    e = setup(rules,
              {"bz": ["T1399"]},
              {"hand": ["T001"], "mana": ["T001", "T001"]})
    _drive(e, {"play": "T001",
               "stop": lambda e: _zone_has(e, "bz", 1, "T001")})
    assert _zone_has(e, "bz", 1, "T001")
    assert not _zone_has(e, "hyper", 1, "T001")
