"""語彙パイロット第625弾: free_cast_trigger
（《轟怒プレスユー》「自分の火のクリーチャーが攻撃する時、それが
そのターンはじめての攻撃でなければ、この呪文をコストを支払わずに
唱えてもよい。相手のパワー4000以下のクリーチャーを１体破壊する」、
pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 手札ゾーン誘発は zone: hand（第515弾。楽楽楽の play_free 型が先例）。
- 攻撃誘発の subject フィルタは {owner: you, filter: {types: [creature],
  civs: [fire]}}（第515弾 C・T・7 型と同型）。
- 「そのターンはじめての攻撃でなければ」は turn_count {kind: attack} > 1。
  turn_count {kind: attack} は現在の攻撃を含んで数える（第589弾の確立。
  apply_batch が _record_history を _collect_triggers より先に呼ぶため、
  誘発の if 評価時点で当該攻撃は数え済み）。1回目の攻撃では 1、
  2回目以降は 2 以上になる。
- 無料で唱えるのは may [play_free {select: {ref: self}}]（第515弾）。
- 本体の破壊は op: destroy＋power_le: 4000（dm22-051 デコピン・クラッシュ
  の登録先例と同文）。
- T1550 プレスユー型: dmrp12-055 と同形。
踏み台: T005（火・スピードアタッカー。攻撃役）、T001（パワー2000。
破壊対象）、T142（火でない攻撃役。対照用）。
may の確認は yes_no 決定で来る。候補が1枚だけの時は選択決定が出ず
自動で決まる。チャージは常に pass。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1550 = ("自分の火のクリーチャーが攻撃する時、それがそのターンはじめての"
             "攻撃でなければ、この呪文をコストを支払わずに唱えてもよい。\n"
             "相手のパワー4000以下のクリーチャーを１体破壊する。")

FORM_1550 = {
    "id": "T1550", "name": "T1550 プレスユー型",
    "types": ["spell"], "civs": ["fire"],
    "cost": 2, "mana": 1, "text": TEXT_1550,
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["fire"]}}},
         "if": {"cmp": [{"turn_count": {"kind": "attack"}}, ">", 1]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "play_free",
                   "select": {"ref": "self", "count": 1}}]}]},
    ],
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"],
                               "power_le": 4000},
                    "count": 1}},
    ],
}

SPELL = "T1550"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot625_parse_and_skeleton():
    d = find(PROTO, "T1550")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1550
    parse_card(d, TABLES)


def test_pilot625_form_matches_json_schema():
    import copy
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1550)))
    assert not errs, [str(e)[:200] for e in errs]


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, attacks=(), yes_plan=(), stop=None, limit=400):
    """attacks の順にプレイヤーを攻撃する。yes_no は出現順に
    yes_plan で答える。チャージとメインは常に pass。"""
    state = {"yes_no": 0, "attacked": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and state["attacked"] < len(attacks):
            want = f"attack:{attacks[state['attacked']]}:player"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            want = yes_plan[state["yes_no"]] \
                if state["yes_no"] < len(yes_plan) else True
            state["yes_no"] += 1
            e.answer([keys.index("yes" if want else "no")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot625_second_attack_casts_free(rules):
    """2回目の攻撃で誘発し、受けると手札から無料で唱えられ、
    相手のパワー2000クリーチャーが破壊される。1回目の攻撃では
    誘発しない（yes_no は2回目の分だけ1回）。"""
    e = setup(rules, {"bz": ["T005", "T005"], "hand": [SPELL],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, attacks=("T005", "T005"), yes_plan=(True,),
                stop=lambda e: _in_zone(e, "graveyard", 0, SPELL))
    assert st["attacked"] == 2
    assert st["yes_no"] == 1
    assert _in_zone(e, "graveyard", 0, SPELL)
    assert not _in_zone(e, "bz", 1, "T001")


def test_pilot625_first_attack_no_trigger(rules):
    """対照: 1回目の攻撃だけでは誘発しない。ターン2に入るまで
    進めても yes_no は出ず、呪文は手札に残る。"""
    e = setup(rules, {"bz": ["T005", "T005"], "hand": [SPELL],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, attacks=("T005",),
                stop=lambda e: e.s.turn >= 2)
    assert st["attacked"] == 1
    assert st["yes_no"] == 0
    assert _in_zone(e, "hand", 0, SPELL)
    assert _in_zone(e, "bz", 1, "T001")


def test_pilot625_nonfire_second_attack_no_trigger(rules):
    """対照: 2回目の攻撃が火でないクリーチャーなら、回数条件は
    満たすが subject フィルタで誘発しない。T142 は召喚酔いの
    ため entered_turn を -1 にして攻撃可能にする。"""
    e = setup(rules, {"bz": ["T005", "T142"], "hand": [SPELL],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    for c in e.bz_tops(0):
        if e.s.cards[c].defn == "T142":
            e.s.cards[c].entered_turn = -1
    st = _drive(e, attacks=("T005", "T142"),
                stop=lambda e: e.s.turn >= 2)
    assert st["attacked"] == 2
    assert st["yes_no"] == 0
    assert _in_zone(e, "hand", 0, SPELL)
    assert _in_zone(e, "bz", 1, "T001")


def test_pilot625_decline_keeps_spell(rules):
    """対照: 2回目の攻撃で誘発しても may を断れば唱えられず、
    呪文は手札に残り、相手クリーチャーも残る。"""
    e = setup(rules, {"bz": ["T005", "T005"], "hand": [SPELL],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, attacks=("T005", "T005"), yes_plan=(False,),
                stop=lambda e: e.s.turn >= 2)
    assert st["attacked"] == 2
    assert st["yes_no"] == 1
    assert _in_zone(e, "hand", 0, SPELL)
    assert _in_zone(e, "bz", 1, "T001")
