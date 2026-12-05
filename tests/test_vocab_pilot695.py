# -*- coding: utf-8 -*-
"""第695弾: dmrp03-006 ジャババ・ハット — 新語彙 when.was_evolution

対象: dmrp03-006（闇 / コスト5 / パワー7000、NEOクリーチャー、
マフィ・ギャング。by_product rp03.jsonl）。同名別刷りなし。

形: 新語彙 `was_evolution: bool`（when キー）。移動レコードの
was_under（移動直前に下にあったカード）の有無で「移動直前に進化
クリーチャーだったか」を判定する。エンジン変更: events.py
_match_when＋defs.py when() の bool 検証＋schema.py＋
card.schema.json 再生成（was_evolution の3行のみ）＋Rust
engine.rs when_match（was_under の有無で照合。Rust 側の move
レコードにも was_under が載る）。cargo check 通過。Rust スタンプ
は再記録しない（第654弾と同一の扱い）。

能力:
- 攻撃誘発（partial の形）: attack → delayed_trigger
  （attack_end、duration during_attack）→ destroy self。
- 新誘発: move to: graveyard, subject: self, was_evolution: true
  → move {ref: self_moved} to: bz, reason: put（墓地から場へ戻す）。

T1660 ジャババ・ハット型（踏み台 T1661 闇の進化元・T1662 闇マナ）。
実挙動: (1) NEO進化で出して攻撃すると attack_end に自壊し、
進化クリーチャーだったため墓地から場へ戻る（下の T1661 は墓地に
残る）。(2) 通常召喚（非進化）で出して攻撃すると自壊するが、
進化クリーチャーではなかったため墓地に残る。

テスト上の注意:
- NEO進化の選択肢は play:T1660:neo、通常召喚は play:T1660。
  進化元が1体だけだと choose_evo_source 決定は出ない。
- 支払い組み合わせが1通りだと pay_mana 決定は出ない（マナは
  同一 defn の T1662 を5枚）。
- 通常召喚では召喚酔いのためターン1に攻撃できない。ターン2の
  攻撃で自壊する（相手ターンを pass で回す）。
- 攻撃時は choose_breaker が出る（double_breaker）。最大値を選ぶ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

ATTACK_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": "self"},
    "effect": [
        {"op": "delayed_trigger",
         "when": {"event": "attack_end"},
         "duration": "during_attack",
         "effect": [
             {"op": "destroy", "select": {"ref": "self"}},
         ]},
    ],
}

RETURN_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "move", "to": "graveyard",
             "subject": "self", "was_evolution": True},
    "effect": [
        {"op": "move", "select": {"ref": "self_moved"},
         "to": "bz", "reason": "put"},
    ],
}

FORM_T1660 = {
    "id": "T1660", "name": "ジャババ・ハット型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 5, "power": 7000, "mana": 1,
    "races": ["マフィ・ギャング"],
    "neo": True,
    "evolve_from": {"civs": ["darkness"]},
    "keywords": ["double_breaker"],
    "abilities": [copy.deepcopy(ATTACK_TRIGGER),
                  copy.deepcopy(RETURN_TRIGGER)],
    "text": ("NEO進化：自分の闇のクリーチャー１体の上に置いてもよい。"
             "（クリーチャーが下にあれば、これをNEO進化クリーチャー"
             "として扱う）W・ブレイカーこのクリーチャーが攻撃する時、"
             "攻撃の後、このクリーチャーを破壊する。このクリーチャー"
             "が墓地に置かれた時、それが墓地に置かれる直前に進化"
             "クリーチャーだったら、このカードをバトルゾーンに戻す。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _generic(d, keys, e):
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "block" and "no_block" in keys:
        e.answer([keys.index("no_block")])
    elif d["kind"] == "choose_breaker":
        e.answer([max(range(len(keys)),
                  key=lambda i: int(keys[i].split(":")[1]))])
    elif d["kind"] == "choose_shields":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def test_pilot695_parse():
    d = find(PROTO, "T1660")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1660
    parse_card(d, TABLES)


def test_pilot695_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1660)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot695_invalid_forms():
    bad = copy.deepcopy(FORM_T1660)
    bad["abilities"][1]["when"]["was_evolution"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1660)
    bad2["abilities"][1]["effect"][0]["reason"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot695_evolved_returns_to_battle_zone(rules):
    """NEO進化で出して攻撃すると attack_end に自壊し、進化クリーチャー
    だったため墓地から場へ戻る。下の T1661 は墓地に残る。"""
    e = setup(rules,
              {"hand": ["T1660"], "mana": ["T1662"] * 5,
               "bz": ["T1661"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(120):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if "T1660" in _defns(e, "bz", 0) and "T1661" in _defns(e, "graveyard", 0):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:T1660:neo" in keys:
            e.answer([keys.index("play:T1660:neo")])
        elif kind == "attack" and "attack:T1660:player" in keys:
            e.answer([keys.index("attack:T1660:player")])
            attacked = True
        elif kind == "main" and d.get("player") == 1 and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "attack" and d.get("player") == 1 and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    assert attacked is True
    assert "T1660" in _defns(e, "bz", 0)
    assert "T1661" in _defns(e, "graveyard", 0)


def test_pilot695_plain_summon_stays_in_graveyard(rules):
    """通常召喚（非進化）で出して攻撃すると自壊するが、進化クリーチャー
    ではなかったため墓地に残る。ターン2の攻撃で自壊する。"""
    e = setup(rules,
              {"hand": ["T1660"], "mana": ["T1662"] * 5,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if "T1660" in _defns(e, "graveyard", 0):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:T1660" in keys:
            e.answer([keys.index("play:T1660")])
        elif kind == "main" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "attack" and "attack:T1660:player" in keys:
            e.answer([keys.index("attack:T1660:player")])
            attacked = True
        elif kind == "attack" and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    assert attacked is True
    assert "T1660" in _defns(e, "graveyard", 0)
    assert "T1660" not in _defns(e, "bz", 0)
