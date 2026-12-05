"""語彙パイロット第520弾: entering_replacement
（出場の置換、pure 2件）。

「出る時、かわりに〜に置く」という出場の
置換は、kind: replace の確立形（第465弾
PP-「P」: when {event: move, to: bz} +
if + instead）で表せる。過去の評価では
「when {to: bz} の replace は登録0件」と
されたが、実際には kind: replace として
実装・登録済みだった（trigger の replace
修飾とは別物）。本弾は適用範囲の拡大で、
新規語彙・エンジン変更はなし:

- ルピア炎鬼型: 「召喚以外の方法で出す時」
  は when の not_reason: summon（第256弾。
  play_free は召喚扱い＝reason: summon の
  ため対象外で正しい）。subject は
  filter のみ（両プレイヤー対象）。
  instead は move {ref: event.subject}
  → graveyard。
- ベイビーポンの助型: 条件は if の all
  [is_turn: opp / cmp cost_of event.subject
  > count mana opp / cmp sum(count bz
  ジョーカーズ, count mana ジョーカーズ)
  >= 3]（cost_of の確立形は PP-「P」と同じ）。
  instead は対象→山札の下＋self→山札の下
  の2段 move。

proto:
- T1394（ルピア炎鬼型）
- T1395（ベイビーポンの助型）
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

FORM_1394 = {
    "id": "T1394", "name": "ルピア炎鬼型",
    "types": ["creature"], "civs": ["darkness", "fire"], "cost": 3,
    "power": 5000, "races": ["ファイアー・バード", "デモニオ"],
    "mana": 1,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "bz", "not_reason": "summon",
                  "subject": {"filter": {"types": ["creature"]}}},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "graveyard", "reason": "put"}]},
    ],
    "text": "プレイヤーが召喚以外の方法でクリーチャーを出す時、その持ち主はかわりにそのクリーチャーを墓地に置く。",
}

FORM_1395 = {
    "id": "T1395", "name": "ベイビーポンの助型",
    "types": ["creature"], "civs": [], "cost": 1,
    "power": 6000, "races": ["ジョーカーズ"], "mana": 1,
    "keywords": ["cannot_attack"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "if": {"all": [
             {"is_turn": "opp"},
             {"cmp": [{"cost_of": "event.subject"}, ">",
                      {"count": {"zone": "mana", "owner": "opp"}}]},
             {"cmp": [{"sum": [
                 {"count": {"zone": "bz", "owner": "you",
                            "filter": {"race_has": "ジョーカーズ"}}},
                 {"count": {"zone": "mana", "owner": "you",
                            "filter": {"race_has": "ジョーカーズ"}}}]},
                      ">=", 3]},
         ]},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "deck", "position": "bottom", "reason": "put"},
             {"op": "move", "select": {"ref": "self"},
              "to": "deck", "position": "bottom", "reason": "put"},
         ]},
    ],
    "text": ("このクリーチャーは攻撃できない。\n"
             "相手のターン中に、相手のマナゾーンにあるカードの枚数よりコストが大きい相手のクリーチャーが出る時、バトルゾーンまたはマナゾーンに自分のジョーカーズが合計３枚以上あれば、相手はかわりにそのクリーチャーを山札の下に置き、その後、このクリーチャーを山札の下に置く。"),
}


def test_parse_and_skeleton_1394():
    d = find(PROTO, "T1394")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1394


def test_parse_and_skeleton_1395():
    d = find(PROTO, "T1395")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1395


def test_pilot520_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1394, FORM_1395):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot520_invalid_forms():
    bad = copy.deepcopy(FORM_1394)
    bad["abilities"][0]["when"]["not_reason"] = "fly"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1395)
    bad["abilities"][0]["if"]["all"][1]["cmp"][1] = "!="
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1394)
    bad["abilities"][0]["group"] = "ninja"   # group は declare 専用
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _zone_has(e, zone, p, defn):
    # bz は共有ゾーンなので controller で絞る（第262弾の作法）
    return any(e.s.cards[c].defn == defn
               and (zone != "bz" or e.s.cards[c].controller == p)
               for c in e.zlist(zone, p))


def _drive(e, plan, limit=600):
    """plan: {play: defn（main でプレイする札）, put: defn
    （choose_cards で選ぶ札）, stop: callable}"""
    for _ in range(limit):
        if plan.get("stop") and plan["stop"](e):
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
            e.answer([keys.index("no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def test_lupia_replaces_own_put():
    """自分の「出す」効果で出るクリーチャーも
    かわりに墓地に置かれる。"""
    e = setup(load_rules(),
              {"bz": ["T1394"], "hand": ["T102", "T001"],
               "mana": ["T706", "T001", "T001"]},
              {"bz": ["T001"]})
    _drive(e, {"play": "T102", "put": "T001",
               "stop": lambda e: _zone_has(e, "graveyard", 0, "T001")})
    assert _zone_has(e, "graveyard", 0, "T001")
    assert not _zone_has(e, "bz", 0, "T001")


def test_lupia_replaces_opponent_put():
    """相手が出すクリーチャーも対象
    （置換の諮問は両プレイヤーに行く）。"""
    e = setup(load_rules(),
              {"bz": ["T1394"]},
              {"hand": ["T102", "T004"],
               "mana": ["T706", "T001", "T001"]})
    _drive(e, {"play": "T102", "put": "T004",
               "stop": lambda e: _zone_has(e, "graveyard", 1, "T004")})
    assert _zone_has(e, "graveyard", 1, "T004")
    assert not _zone_has(e, "bz", 1, "T004")


def test_lupia_summon_not_replaced():
    """対照: 通常召喚（reason: summon）は置換されない。"""
    e = setup(load_rules(),
              {"bz": ["T1394"], "hand": ["T001"],
               "mana": ["T001", "T001"]},
              {"bz": ["T001"]})
    _drive(e, {"play": "T001",
               "stop": lambda e: _zone_has(e, "bz", 0, "T001")})
    assert _zone_has(e, "bz", 0, "T001")
    assert not _zone_has(e, "graveyard", 0, "T001")


def test_babypon_replaces_big_entry():
    """相手ターンに、コストが相手のマナ枚数より
    大きい相手クリーチャーが出る時、対象と
    自分自身が山札の下に置かれる
    （ジョーカーズ合計3枚: bz 2＋マナ 1）。"""
    e = setup(load_rules(),
              {"bz": ["T1395", "T408"], "mana": ["T409"]},
              {"hand": ["T102", "T004"], "mana": ["T706", "T001"]})
    _drive(e, {"play": "T102", "put": "T004",
               "stop": lambda e: _zone_has(e, "deck", 0, "T1395")})
    assert _zone_has(e, "deck", 1, "T004")        # 対象は相手の山札の下
    assert not _zone_has(e, "bz", 1, "T004")
    assert _zone_has(e, "deck", 0, "T1395")       # 自分も山札の下
    assert not _zone_has(e, "bz", 0, "T1395")


def test_babypon_not_enough_jokers():
    """対照: ジョーカーズ合計2枚では置換されない。"""
    e = setup(load_rules(),
              {"bz": ["T1395", "T408"], "mana": ["T001"]},
              {"hand": ["T102", "T004"], "mana": ["T706", "T001"]})
    _drive(e, {"play": "T102", "put": "T004",
               "stop": lambda e: _zone_has(e, "bz", 1, "T004")})
    assert _zone_has(e, "bz", 1, "T004")
    assert _zone_has(e, "bz", 0, "T1395")


def test_babypon_cost_not_greater():
    """対照: コストが相手のマナ枚数以下なら置換されない。"""
    e = setup(load_rules(),
              {"bz": ["T1395", "T408"], "mana": ["T409"]},
              {"hand": ["T102", "T001"], "mana": ["T706", "T001"]})
    _drive(e, {"play": "T102", "put": "T001",
               "stop": lambda e: _zone_has(e, "bz", 1, "T001")})
    assert _zone_has(e, "bz", 1, "T001")
    assert _zone_has(e, "bz", 0, "T1395")
