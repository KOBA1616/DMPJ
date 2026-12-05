"""第653弾: battle_loser_not_destroyed_vs_self（dm20-025
封魔ボルティス）。

- 水・コスト3・パワー5000・グランド・デビル。キーワードは
  blocker＋cannot_attack。ブロッカーの括弧書きは旧式の説明文で、
  blocker キーワードが能力本体。
- 「クリーチャーが、このクリーチャーとのバトルに負けて破壊される
  時、そのクリーチャーは破壊されずバトルゾーンに留まる。」は
  kind: replace＋when {event: move, from: bz, to: graveyard,
  reason: destroy, battle: true, opponent: self}＋instead: [] で
  表す。バトルの敗者移動レコードは opponent（第673弾のエンジン
  変更）を持つため、when の opponent: self で「このクリーチャー
  とのバトル」に絞れる。instead: [] は dmr02-004 の確立形（移動
  を取り消して場に留まる）。subject の絞り込みは不要（負けた側は
  どちらのプレイヤーのクリーチャーでもよい）。
- テスト上の注意: T1578 は cannot_attack のため攻撃できない。
  バトルは相手ターンに相手クリーチャーが攻撃してきてブロックする
  形で作る。自分のターン1は main・attack とも pass で進める。
  停止は turn >= 3（自分のターン2の開始。バトルは相手ターン中に
  解決済み）で取る。bz は共有ゾーンのため bz_tops(p) で照合する
  （第652弾の教訓）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import copy  # noqa: E402
import json  # noqa: E402
import pathlib  # noqa: E402

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()


@pytest.fixture(scope="module")
def rules():
    return full_rules()


FORM_1578 = {
    "id": "T1578",
    "name": "封魔ボルティス",
    "types": ["creature"],
    "civs": ["water"],
    "cost": 3,
    "power": 5000,
    "races": ["グランド・デビル"],
    "mana": 1,
    "text": "ブロッカー(相手クリーチャーが攻撃する時、このクリーチャーをタップして、その攻撃を阻止してもよい。その後、その相手クリーチャーとバトルする)\nこのクリーチャーは攻撃できない。\nクリーチャーが、このクリーチャーとのバトルに負けて破壊される時、そのクリーチャーは破壊されずバトルゾーンに留まる。",
    "keywords": ["blocker", "cannot_attack"],
    "abilities": [
        {
            "kind": "replace",
            "when": {
                "event": "move",
                "from": "bz",
                "to": "graveyard",
                "reason": "destroy",
                "battle": True,
                "opponent": "self",
            },
            "instead": [],
        },
    ],
}


def test_pilot653_parse_and_skeleton():
    d = find(PROTO, "T1578")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1578
    parse_card(d, TABLES)


def test_pilot653_form_matches_json_schema():
    import jsonschema
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1578)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot653_invalid_forms():
    bad = copy.deepcopy(FORM_1578)
    bad["abilities"][0]["when"]["event"] = "movee"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_1578)
    bad2["abilities"][0]["instead"] = "nothing"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _in_bz(e, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.bz_tops(p))


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def _tapped_in_bz(e, p, defn):
    for c in e.bz_tops(p):
        if e.s.cards[c].defn == defn:
            return e.s.cards[c].tapped
    return False


def _drive(rules, attacker, block_with):
    """相手ターンの攻撃でバトルを作る。自分のターン1は main・attack
    とも pass。相手は attacker でプレイヤーへ攻撃し、block_with が
    "T1578" なら T1578 でブロックし、"no_block" ならブロックしない。
    turn >= 3（自分のターン2の開始）まで進めて返す。"""
    e = setup(rules,
              {"bz": ["T1578"], "shield": ["T001"] * 5},
              {"bz": [attacker], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"attacked": 0, "blocked": False}
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 1:
            want = f"attack:{attacker}:player"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and d.get("player") == 0:
            if block_with == "T1578":
                idx = next(i for i, k in enumerate(keys) if "T1578" in k)
                e.answer([idx])
                state["blocked"] = True
            else:
                e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn >= 3:
            break
    return e, state


def test_pilot653_block_loser_stays(rules):
    """T001（2000）が攻撃し T1578（5000）がブロック: T001 は負けるが
    破壊されず場に留まる（タップされたまま）。T1578 も場に残る。
    シールドは5枚のまま。"""
    e, st = _drive(rules, "T001", "T1578")
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_bz(e, 1, "T001")
    assert _tapped_in_bz(e, 1, "T001")
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert _in_bz(e, 0, "T1578")
    assert len(e.zlist("shield", 0)) == 5


def test_pilot653_block_loser_self_dies(rules):
    """対照: T142（13000）が攻撃し T1578 がブロック: T1578 が負けて
    破壊される（負けた側が T1578 自身の時は置換が発火しない）。
    T142 は場に残る。"""
    e, st = _drive(rules, "T142", "T1578")
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_zone(e, "graveyard", 0, "T1578")
    assert _in_bz(e, 1, "T142")


def test_pilot653_no_block_shield_breaks(rules):
    """対照（ブロックなし）: 攻撃が通り、シールドが1枚減る。
    T001 は場に残る。"""
    e, st = _drive(rules, "T001", "no_block")
    assert st["attacked"] == 1
    assert not st["blocked"]
    assert _in_bz(e, 1, "T001")
    assert len(e.zlist("shield", 0)) == 4
