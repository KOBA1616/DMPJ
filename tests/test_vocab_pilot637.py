"""第637弾 ability_history_condition（「このターン中に相手のクリーチャーが１体も
《聖鎧亜キング・アルカディアスP'S》の能力によって墓地に置かれていなければ」）の
語彙パイロット。

T1562 アルカディアスP'S型（光/闇・コスト7・パワー9000・エンジェル・コマンド／
ロスト・クルセイダー・進化：多色クリーチャー・W・ブレイカー）:
- 出場の置換そのものは確立形（26-s003 聖鎧亜キング・アルカディアス。kind: replace＋
  when {event: move, to: bz, subject: {owner: opp, filter: {types: [creature],
  multicolor: false}}}＋instead [move {ref: event.subject} to: graveyard,
  reason: put]）。
- 「このターン中に〜の能力によって墓地に置かれていなければ」は mark 機構で表す。
  置換が適用される時に op: mark {name: arcadia_put, of_self: true} で印を付け、
  置換の if: {not: {self_marked: arcadia_put}} でそのターンの再適用を防ぐ。
  mark の既定スコープは turn（ターンが変わると消える）。of_self＋self_marked の
  対で印はカード実体ごとになる（dm25ex2-045 の game スコープ＋marked は
  プレイヤーごとの印で、こちらは別形）。置換の if の env には self が入る
  （events.py _replacement）。
- 多色でないことの判定は filter {multicolor: false}（26-s003 と同じ形）。

試験用カード: T001（自然・コスト2・パワー2000＝非多色の出場役）、T030（光/水・
コスト2・パワー2000＝多色の出場役）。相手のマナは T001×6（自然）＋T030×2
（光/水）で、T001×3＋T030×1 の4回の出場をまかなう。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1562 = {
    "id": "T1562", "name": "アルカディアスP'S型",
    "types": ["creature", "evolution"], "civs": ["light", "darkness"],
    "cost": 7, "power": 9000,
    "races": ["エンジェル・コマンド", "ロスト・クルセイダー"], "mana": 1,
    "evolve_from": {"multicolor": True},
    "text": ("進化：多色クリーチャー１体の上に置く。\nＷ・ブレイカー\n"
             "相手の、多色ではないクリーチャーが出る時、このターン中に相手のクリーチャーが１体も《聖鎧亜キング・アルカディアスP'S》の能力によって墓地に置かれていなければ、かわりにそのクリーチャーを墓地に置く。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"],
                                         "multicolor": False}}},
         "if": {"not": {"self_marked": "arcadia_put"}},
         "instead": [
             {"op": "mark", "name": "arcadia_put", "of_self": True},
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "graveyard", "reason": "put"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot637_parse_and_skeleton():
    d = find(PROTO, "T1562")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1562
    parse_card(d, TABLES)


def test_pilot637_form_matches_json_schema():
    import copy
    import json
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1562)))
    assert not errs, [str(e)[:200] for e in errs]


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive(rules):
    """相手ターン1に T001→T001→T030 を順に出し、自ターン2を挟んで相手ターン2に
    T001 を出す。戻り値は (e, state1, state2) で、state1 は相手ターン1の終わり
    （自ターン2の最初の決定時点）の相手 bz／墓地、state2 は相手ターン2の出場後
    の相手 bz／墓地。"""
    e = setup(rules,
              {"bz": ["T1562"], "shield": ["T001"] * 5},
              {"hand": ["T001", "T001", "T030", "T001"],
               "mana": ["T001"] * 6 + ["T030"] * 2,
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    # 相手ターン1に出す順番（main の play 選択肢から選ぶ）
    plays_t1 = ["T001", "T001", "T030"]
    plays_t2 = ["T001"]
    state1 = None
    state2 = None
    played = 0
    for _ in range(300):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if state1 is None and e.s.turn == 3:
            state1 = (sorted(_defns(e, "bz", 1)),
                      sorted(_defns(e, "graveyard", 1)))
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if played >= 4 and state2 is None and e.s.turn == 4 \
                and kind != "pay_mana":
            state2 = (sorted(_defns(e, "bz", 1)),
                      sorted(_defns(e, "graveyard", 1)))
            return e, state1, state2
        if kind == "main" and d["player"] == 1:
            want = plays_t1 if e.s.turn == 2 else plays_t2
            idx = played if e.s.turn == 2 else played - 3
            if idx < len(want) and f"play:{want[idx]}" in keys:
                e.answer([keys.index(f"play:{want[idx]}")])
                played += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("出場の解決を確認できなかった")


def test_pilot637_replace_once_per_turn(rules):
    """相手ターン1: 1体目の T001 は墓地へ置換、2体目の T001 と多色 T030 は
    そのまま出る。相手ターン2（印は消えている）: T001 は再び墓地へ置換。"""
    e, state1, state2 = _drive(rules)
    assert state1 is not None and state2 is not None
    bz1, grave1 = state1
    assert bz1 == ["T001", "T030"], bz1
    assert grave1 == ["T001"], grave1
    bz2, grave2 = state2
    assert bz2 == ["T001", "T030"], bz2
    assert grave2 == ["T001", "T001"], grave2
    assert "T1562" in _defns(e, "bz", 0)
