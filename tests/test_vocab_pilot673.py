# -*- coding: utf-8 -*-
"""第673弾: cannot_remove_seal — 「クリーチャーは封印を外せない」（禁断）。

形: 新許可アクション seal_release（permissions.yaml に追加、既定 true）。
- コマンドが出た時の seal_release タスクは、出たコマンドの seal_release 許可で
  門番する（events.py の push 部位）。禁断が出ている間はタスク自体を積まない。
- remove_seal op は、発生源（env["self"]）の seal_release 許可で門番する
  （ops.py）。クリーチャー発生源は禁断の static（affects: bz の全クリーチャー、
  deny: [attack_player, attack_creature, seal_release]）で禁じられ、呪文など
  対象外の発生源は既定 true で通る。
- Rust は push 部位に同じ門番を入れた（engine.rs）。remove_seal の Rust 実装は
  無いため Python フォールバック。スタンプは既に陳腐化しており再記録しない。

テスト上の注意:
- T129（封印試獣・トビラ）は CIP で自分に封印を2つ付ける。T131（試作コマンド獣）
  は闇・ソニック・コマンド。T132（封印試獣・ハズシ）は CIP で remove_seal。
- dmx23-045 リベレーション・オブ・ジ・エンドは呪文面の remove_seal の対照役
  （火・コスト9。破壊対象として相手 bz に T001 を置く）。
- T1607 は setup の bz に直接置く（entered_turn=0）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1607 = {
    "id": "T1607", "name": "封印試獣・キンダン",
    "types": ["creature"], "civs": ["fire"],
    "cost": 9, "power": 9999, "mana": 1,
    "text": "クリーチャーは攻撃できない。クリーチャーは封印を外せない。",
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"]}},
         "mod": {"deny": ["attack_player", "attack_creature", "seal_release"]}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _answer_default(e, d):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] in ("yes_no", "may"):
        e.answer([keys.index("yes") if "yes" in keys else 0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def drive(e, stop_at_play=None, max_steps=400):
    """判断を既定の答えで処理し続ける。stop_at_play がメインの選択肢に出たらそれを出して止める。"""
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done"
        keys = [o["key"] for o in d["options"]]
        if stop_at_play and d["kind"] == "main" and stop_at_play in keys:
            e.answer([keys.index(stop_at_play)])
            return "played"
        _answer_default(e, d)
    raise AssertionError("drive did not settle")


def settle(e, max_steps=14):
    """効果の解決を済ませる。次のメインの判断が出たら止める（答えない）。
    出た判断の kind 一覧も返す。"""
    kinds = []
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done", kinds
        kinds.append(d["kind"])
        if d["kind"] == "main":
            return "main", kinds
        _answer_default(e, d)
    return "capped", kinds


def _find(e, defn, zone="bz", p=0):
    return [c for c in e.zlist(zone, p) if e.s.cards[c].defn == defn]


def test_pilot673_parse():
    assert parse_card(FORM_T1607, TABLES) is not None


def test_pilot673_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1607))
    assert errs == [], [e.message for e in errs]


def test_pilot673_invalid():
    # 未知の許可アクションは DefError。seal_release は permissions.yaml にあるので通る。
    bad = copy.deepcopy(FORM_T1607)
    bad["abilities"][0]["mod"]["deny"] = ["seal_release", "unknown_action_xyz"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot673_command_seal_release_blocked(rules):
    """禁断が出ている間、コマンドが出ても封印は外れない（seal_release タスクが積まれない）。"""
    e = setup(rules, {"bz": ["T1607"], "hand": ["T129", "T131"], "mana": ["T127"] * 7}, {})
    assert drive(e, "play:T129") == "played"
    settle(e)
    g = _find(e, "T129")[0]
    assert len(e.s.cards[g].seals) == 2
    assert drive(e, "play:T131") == "played"
    _, kinds = settle(e)
    assert "seal_release" not in kinds   # 解放の諮問自体が出ない
    assert len(e.s.cards[g].seals) == 2   # 封印は2つのまま
    cmd = _find(e, "T131")[0]
    assert e.permits(cmd, "seal_release") is False
    assert e.permits(cmd, "attack_player") is False   # 既存の攻撃禁止も生きている


def test_pilot673_creature_remove_seal_blocked(rules):
    """禁断が出ている間、クリーチャーの remove_seal は働かない（諮問も出ず封印は残る）。"""
    e = setup(rules, {"bz": ["T1607"], "hand": ["T129", "T132"],
                      "mana": ["T127"] * 4 + ["T003"] * 3}, {})
    assert drive(e, "play:T129") == "played"
    settle(e)
    g = _find(e, "T129")[0]
    assert len(e.s.cards[g].seals) == 2
    gy_before = len(e.zlist("graveyard", 0))
    assert drive(e, "play:T132") == "played"
    _, kinds = settle(e)
    assert "choose_cards" not in kinds   # remove_seal の選択諮問が出ない
    assert len(e.s.cards[g].seals) == 2
    assert len(e.zlist("graveyard", 0)) == gy_before
    assert e.permits(_find(e, "T132")[0], "seal_release") is False


def test_pilot673_spell_remove_seal_still_works(rules):
    """呪文の remove_seal は禁断の影響を受けない（発生源がクリーチャーでない）。"""
    e = setup(rules, {"bz": ["T1607"], "hand": ["T129", "dmx23-045"],
                      "mana": ["T127"] * 4 + ["T005"] * 9},
              {"bz": ["T001"]})
    assert drive(e, "play:T129") == "played"
    settle(e)
    g = _find(e, "T129")[0]
    assert len(e.s.cards[g].seals) == 2
    assert drive(e, "play:dmx23-045") == "played"
    settle(e)
    assert len(e.s.cards[g].seals) == 1   # 呪文で1つ外れた
    assert _find(e, "T001", "graveyard", 1)   # 破壊も解決した
