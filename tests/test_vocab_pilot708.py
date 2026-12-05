# -*- coding: utf-8 -*-
"""第708弾: grant_mach_fighter_keyword — 自分のクリーチャーすべてに
「マッハファイター」を与える。

対象: dm24ex3-rp1s09 哀樹の夜 シンベロム（自然 / コスト10 / パワー12000 /
デーモン・コマンド／超化獣、ハイパー）。text は公式行に一致
（by_product 24ex3.jsonl）。同名別刷り dm24ex3-rp1sec07 / dm24rp1-s09 /
dm24rp1-sec07（未登録、同名・同文明・同コスト・同パワー）は
source.aliases に畳み込む。

新語彙なし。形は既存語彙の組み合わせ:
- マッハファイターの機械的実体は allow: [{action: attack_creature,
  other: {tapped: false}}]（dm01-031 等の自己 static の確立形。第689弾の
  注記どおり mach_fighter 自体は keywords.yaml に無いため、キーワード名の
  grant ではなく allow の付与で表す）。
- 「自分のクリーチャーすべて」への付与は static {affects: {zone: bz,
  owner: you, filter: {types: [creature]}}, mod: {allow: [...]}}。
  affects のセレクタ形は dm25-011（第714弾）の確立形。
- ハイパー面の差分は partial の通り {hyper: true} 条件の static
  （power +6000・quad_breaker 付与）と攻撃誘発で表す。マッハファイター
  付与は基本能力のため条件なし。

テスト上の注意:
- 攻撃決定の観測には場のクリーチャーを使う（setup の bz は entered_turn=0
  で召喚酔いなし）。charge・main は pass で進める。
- 相手の T005 はアンタップのまま置く。付与が無ければアンタップしている
  クリーチャーは攻撃対象にならない（505.2）。
- T1690 自身の攻撃誘発（ハイパー時）は T1690 が攻撃した時にしか発火
  しないため、T001 の攻撃選択肢の観測には影響しない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1690 = {
    "id": "T1690", "name": "シンベロム型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 10, "mana": 1, "power": 12000,
    "races": ["デーモン・コマンド", "超化獣"],
    "hyper": True,
    "text": ("T・ブレイカー\n"
             "自分のクリーチャーすべてに「マッハファイター」を与える。\n"
             "ハイパー化：自分の他のクリーチャーを１体タップする。"),
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self", "mod": {"power": 6000},
         "if": {"hyper": True}},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["quad_breaker"]}, "if": {"hyper": True}},
        {"kind": "trigger", "when": {"event": "attack", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "move",
              "select": {"zone": "mana", "owner": "you", "count": 1,
                         "filter": {"types": ["creature"]}},
              "to": "bz", "reason": "put"}]}],
         "if": {"hyper": True}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"allow": [{"action": "attack_creature",
                            "other": {"tapped": False}}]}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot708_parse():
    d = find(PROTO, "T1690")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1690
    parse_card(d, TABLES)


def test_pilot708_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1690)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot708_invalid_forms():
    bad = copy.deepcopy(FORM_T1690)
    bad["abilities"][2]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1690)
    bad["abilities"][3]["affects"]["zone"] = "frobnicate_zone"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _attack_keys(rules, own_bz, max_steps=100):
    """ターン1の攻撃決定の選択肢 key 一覧を返す。"""
    e = setup(rules,
              {"bz": own_bz, "shield": ["T001"] * 5},
              {"bz": ["T005"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and e.s.active == 0:
            return keys
        if kind in ("charge", "main"):
            e.answer([keys.index("pass")])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("攻撃決定に到達しなかった")


def test_pilot708_grant_lets_ally_attack_untapped(rules):
    """T1690 がいると、味方の T001 はアンタップしている T005 を
    攻撃できる。"""
    keys = _attack_keys(rules, ["T1690", "T001"])
    assert "attack:T001:T005" in keys, keys
    assert "attack:T001:player" in keys, keys


def test_pilot708_without_grant_cannot_attack_untapped(rules):
    """対照: T1690 がいなければ、T001 はアンタップしている T005 を
    攻撃できない。"""
    keys = _attack_keys(rules, ["T001"])
    assert "attack:T001:T005" not in keys, keys
    assert "attack:T001:player" in keys, keys
