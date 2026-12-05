# -*- coding: utf-8 -*-
"""第713弾: break_replacement_by_breaker — このクリーチャーがシールド
をブレイクする時、相手はそのシールドを手札に加えるかわりに墓地に置く。

対象: dm25ex1-mc007 暗黒凰ゼロ・フェニックス（闇／火 / コスト7、
パワー11000、フェニックス、進化V）。text は by_product の公式行に
一致。「マナゾーンに置く時タップして置く」は多色カードの既定
（405.1）で満たされるため能力なし（第731弾と同一）。

新語彙なし。既存語彙の組み合わせ:
- 進化Vは evolve_from のフィルタのリスト（闇1体＋火1体。dm24-038
  の確立形）。
- 「このクリーチャーがシールドをブレイクする時」は kind: replace＋
  when {event: break, subject: self}。ブレイクの諮問レコードは
  subject にブレイカー（生きていれば）を載せる（events.py
  _break_consult）。instead は move {select: {ref: event.shield},
  to: graveyard, reason: put}（event.shield の参照は第146弾の
  確立形）。置換後はそのシールドが chosen から外れるため
  S・トリガー宣言も手札への最終移動も起きない（第146弾）。
- 「このクリーチャーが離れた時」は kind: trigger＋when {event: move,
  from: bz, subject: self}。相手の手札2枚捨ては choose {select:
  {zone: hand, owner: opp, count: 2}, chooser: opp, as: d}＋move
  {select: {ref: d}, to: graveyard, reason: discard}。相手マナから
  2枚までの墓地送りは may＋choose {select: {zone: mana, owner: opp,
  count: 2, up_to: true}, as: m}＋move {select: {ref: m},
  to: graveyard, reason: put}。

テスト上の注意:
- シナリオは自分のターン1から始まる。手札は空で、先手のターン1に
  ドローは無い（500.6）。T1695 は setup の bz に置く
  （entered_turn=0 で召喚酔いなし）。
- ブレイクの置換は必須（optional なし）で候補が1件だけのため、
  choose_replacement 決定は出ず自動適用される（第635弾と同一）。
  発火の有無は墓地・手札の状態で判定する。T1695 がブレイクした
  シールドは墓地へ、T005 がブレイクしたシールドは手札へ行く。
- W・ブレイカーは breaks が2通りしかないため choose_breaker は
  出ない（第665弾と同一）。
- 離れた時の検証では相手ターン1に T056（試験用破壊呪文）で破壊
  する。T056 のコスト3は闇マナ3枚で払うが、支払いの組み合わせが
  1通りしかないと pay_mana 決定自体が出ない（第679弾と同一）。
  破壊対象が T1695 だけの時も choose は出ない。
- ブレイクされたシールドはシールドの持ち主の手札へ行く。相手の
  シールドをブレイクした時の相手の手札枚数の照合は、捨て枚数＋
  ドロー＋ブレイク枚数を合算すること（第709弾の教訓）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1695 = {
    "id": "T1695", "name": "暗黒凰ゼロ・フェニックス型",
    "types": ["creature", "evolution"], "civs": ["darkness", "fire"],
    "cost": 7, "power": 11000,
    "races": ["フェニックス"], "mana": 1,
    "evolve_from": [{"civs": ["darkness"], "types": ["creature"]},
                    {"civs": ["fire"], "types": ["creature"]}],
    "text": "進化V：闇のクリーチャー１体と火のクリーチャー１体の上に重ねつつ置く。\nW・ブレイカー\nこのクリーチャーがシールドをブレイクする時、相手はそのシールドを手札に加えるかわりに墓地に置く。\nこのクリーチャーが離れた時、相手は自身の手札を２枚選んで捨てる。その後、自分は相手のマナゾーンからカードを２枚まで選んでもよい。相手はそれを墓地に置く。",
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "break", "subject": "self"},
         "instead": [{"op": "move",
                      "select": {"ref": "event.shield"},
                      "to": "graveyard", "reason": "put"}]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp",
                         "count": 2, "chooser": "opp"},
              "as": "d"},
             {"op": "move",
              "select": {"ref": "d"},
              "to": "graveyard", "reason": "discard"},
             {"op": "may",
              "body": [{"op": "choose",
                        "select": {"zone": "mana", "owner": "opp",
                                   "count": 2, "up_to": True},
                        "as": "m"},
                       {"op": "move",
                        "select": {"ref": "m"},
                        "to": "graveyard", "reason": "put"}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot713_parse():
    d = find(PROTO, "T1695")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1695
    parse_card(d, TABLES)


def test_pilot713_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1695)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot713_invalid_forms():
    bad = copy.deepcopy(FORM_T1695)
    bad["abilities"][0]["instead"][0]["op"] = "frobnicate_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1695)
    bad["abilities"][1]["effect"][0]["as"] = 123
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player=0):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _run_break(rules, card_id="T1695", max_steps=500):
    """T1695 で相手プレイヤーを攻撃し2枚ブレイクした後、T005 でも
    攻撃して2枚ブレイクする。自分のターン2（turn 3）の最初の決定で
    返す。"""
    e = setup(rules,
              {"bz": [card_id, "T005"], "shield": ["T001"] * 5},
              {"bz": [], "hand": [], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = []
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 3:
            return e
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "attack" and e.s.active == 0 and len(attacked) < 2:
            want = card_id if not attacked else "T005"
            hit = next((i for i, k in enumerate(keys)
                        if k == f"attack:{want}:player"), None)
            assert hit is not None, keys
            e.answer([hit])
            attacked.append(want)
            continue
        if kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "block":
            e.answer([keys.index("no_block")])
            continue
        if kind == "choose_replacement":
            # 候補が1件だけの必須置換は決定が出ず自動適用されるため、
            # ここに来るのは想定外の複数候補の時だけ。先頭を選ぶ。
            assert keys[0].startswith("replace:"), keys
            e.answer([0])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("ターン3に到達しなかった")


def test_pilot713_own_breaks_go_to_graveyard(rules):
    """T1695 がブレイクしたシールド2枚は墓地へ行く。T005 がブレイ
    クしたシールド2枚は手札へ行く（置換は T1695 のブレイクにだけ
    働く）。"""
    e = _run_break(rules)
    assert sorted(_defns(e, "graveyard", 1)) == ["T001", "T001"], \
        _defns(e, "graveyard", 1)
    # 相手の手札: ターン開始ドロー1枚＋T005 のブレイク2枚＝3枚。
    assert sorted(_defns(e, "hand", 1)) == ["T001"] * 3, _defns(e, "hand", 1)
    assert len(e.zlist("shield", 1)) == 1, len(e.zlist("shield", 1))


def _run_leave(rules, card_id="T1695", max_steps=500):
    """相手ターン1に T056 で T1695 を破壊する。離れた時の誘発で
    相手が手札2枚を捨て、may で相手マナ2枚を墓地へ送る。自分の
    ターン2（turn 3）の最初の決定で返す。"""
    e = setup(rules,
              {"bz": [card_id], "shield": ["T001"] * 5},
              {"bz": [], "hand": ["T056", "T001", "T001", "T001"],
               "mana": ["T056", "T056", "T056", "T001", "T001"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    seen = {"cast": False, "discard_choice": False, "may": False,
            "mana_choice": False}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 3:
            return e, seen
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main" and e.s.active == 1 and not seen["cast"]:
            hit = next((i for i, k in enumerate(keys)
                        if k == "play:T056"), None)
            assert hit is not None, keys
            e.answer([hit])
            seen["cast"] = True
            continue
        if kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "block":
            e.answer([keys.index("no_block")])
            continue
        if kind == "yes_no":
            seen["may"] = True
            e.answer([keys.index("yes")])
            continue
        if kind == "choose_cards":
            if not seen["discard_choice"]:
                seen["discard_choice"] = True
                assert d.get("min") == 2, d
                e.answer(list(range(2)))
            else:
                seen["mana_choice"] = True
                # 相手マナの T001 を2枚選ぶ（T056 はタップ済みで残す）。
                picks = [i for i, k in enumerate(keys)
                         if ":T001:" in k][:2]
                assert len(picks) == 2, keys
                e.answer(picks)
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("ターン3に到達しなかった")


def test_pilot713_leave_triggers_discard_and_mana_mill(rules):
    """T1695 が離れた時、相手は手札2枚を捨て、may で相手マナの
    T001 2枚が墓地へ送られる。唱えた T056 も墓地にある。"""
    e, seen = _run_leave(rules)
    assert seen["cast"] is True, seen
    assert seen["discard_choice"] is True, seen
    assert seen["may"] is True, seen
    assert seen["mana_choice"] is True, seen
    assert _bz_defns(e, 0) == [], _bz_defns(e, 0)
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T001"], \
        _defns(e, "hand", 1)
    assert sorted(_defns(e, "graveyard", 1)) == \
        ["T001", "T001", "T001", "T001", "T056"], _defns(e, "graveyard", 1)
    assert sorted(_defns(e, "mana", 1)) == ["T056"] * 3, _defns(e, "mana", 1)
    assert len(e.zlist("shield", 1)) == 5, len(e.zlist("shield", 1))
