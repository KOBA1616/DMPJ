# -*- coding: utf-8 -*-
"""第726弾: after_attack_destroy（可能なら攻撃し、その攻撃の
後で破壊する）— opt_reduce.then への attack_destroy_require 追加

対象: T1710 我我我型（火、コスト8、ビートジョッキー/
レクスターズ、W・ブレイカー、スピードアタッカー）。
実カードは dm25ex3-sp1 我我我ガイアール・ブランド
（alias 7件）と dmart10-002 オプティマスプライマル
[我我我ガイアール・ブランド]。両 partial は離脱時誘発
（全アンタップ＋スピードアタッカー付与）まで構築済みで、
残りはコスト条項のみだった（ラウンド245差し戻し）。

第545弾（ブランド ＜ガイアール・ゼロ.Star＞）との差分は
「そうしたら、このターンこのクリーチャーは可能なら
攻撃し」の強制が付く点だけ。最小追加は then の新値1つ:
- defs.py: opt_reduce.then の enum に attack_destroy_require
  を追加。
- schema.py: 同 enum を追加し card.schema.json を再生成。
- turn.py: attack_destroy の delayed_trigger（attack_end で
  自壊）に加え、move to bz の delayed_trigger で
  modify {mod: {require: [attack]}, duration: end_of_turn}
  を登録する（require は st_attack が pass 選択肢を消す形で
  消費する既存機構）。
- Rust: delayed が残る局面は dmcore が uns("delayed") で
  Python に落とすため、鏡像実装は不要（attack_destroy と
  同じ）。rust_sync で等価性と stamp を確認する。

T1710 の実挙動: (1) reduce で召喚すると、そのターンの
攻撃ステップで pass が消え、攻撃せざるを得ない。攻撃後は
破壊される。(2) normal で召喚すると pass があり、攻撃
しても破壊されない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

AMOUNT_EXPR = {
    "sum": [3, {"mul": [3, {"min": [
        {"turn_count": {"kind": "summon", "owner": "you",
                        "filter": {"types": ["creature"],
                                   "civs": ["fire"]}}},
        1]}]}],
}

FORM_T1710 = {
    "id": "T1710", "name": "我我我型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 8, "power": 9000,
    "races": ["ビートジョッキー", "レクスターズ"], "mana": 1,
    "keywords": ["double_breaker", "speed_attacker"],
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": AMOUNT_EXPR,
                                "then": "attack_destroy_require",
                                "floor": 0}}},
    ],
    "text": ("このクリーチャーを、コストを３少なくし、さらに、"
             "このターン自分の他の火のクリーチャーを召喚していれば、"
             "追加で３少なくして召喚してもよい。そうしたら、"
             "このターンこのクリーチャーは可能なら攻撃し、"
             "その攻撃の後でこのクリーチャーを破壊する。ただし、"
             "コストは０以下にはならない。スピードアタッカー。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot726_parse():
    d = find(PROTO, "T1710")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1710
    parse_card(d, TABLES)


def test_pilot726_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1710)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot726_invalid_forms():
    bad = copy.deepcopy(FORM_T1710)
    bad["abilities"][0]["mod"]["opt_reduce"]["then"] = "attack_destroy_all"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _summon(rules, mode, seed=97):
    """T1710 を mode で召喚し、攻撃ステップの選択肢と
    攻撃後の状態を返す（第545弾の駆動形を踏襲）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1710"],
               "mana": ["T376", "T005"] + ["T001"] * 10,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": seed})
    played = False
    attack_keys = None
    for _ in range(800):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if played and e.s.active == 1:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T1710" in keys:
            e.answer([keys.index("play:T1710")])
            played = True
        elif kind == "choose_cards" and "reduce" in keys:
            e.answer([keys.index(mode)])
        elif kind == "attack" and played and attack_keys is None:
            attack_keys = list(keys)
            if "attack:T1710:player" in keys:
                e.answer([keys.index("attack:T1710:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "declare_strigger":
            e.answer([])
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
    return e, played, attack_keys


def _in(e, zone, defn, p=0):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, p))


def test_pilot726_reduce_forces_attack_then_destroys(rules):
    """reduce で召喚すると「可能なら攻撃する」が付く:
    攻撃先がプレイヤーしかない局面では攻撃判断自体が
    表面化せず（単一候補の自動解決。pass は require で
    消えている）、シールドが2枚ブレイクされ、攻撃後に
    T1710 は破壊される。"""
    e, played, attack_keys = _summon(rules, "reduce")
    assert played
    assert attack_keys is None                  # 攻撃は自動で実行された
    assert len(e.zlist("shield", 1)) == 1       # 3 − 2（W・ブレイカー）
    assert _in(e, "graveyard", "T1710")         # 攻撃の後で破壊
    assert not _in(e, "bz", "T1710")


def test_pilot726_normal_no_force_not_destroyed(rules):
    """対照: normal で召喚すると pass があり、攻撃しても
    破壊されない。"""
    e, played, attack_keys = _summon(rules, "normal", seed=98)
    assert played
    assert attack_keys is not None
    assert "pass" in attack_keys
    assert _in(e, "bz", "T1710")
    assert not _in(e, "graveyard", "T1710")
