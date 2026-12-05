# -*- coding: utf-8 -*-
"""第710弾: battle_does_not_occur_when_blocking — このクリーチャーが攻撃を
ブロックしたとき、バトルは行われない。

対象: dm06-072 不屈の使徒チーキ・クーレ（光 / コスト5、パワー1000）。
text は公式行に一致。keywords は blocker＋cannot_attack（partial 済み）。

新語彙なし。形は第280弾の確立形（dm06-032 ピーカプ・リザードの攻撃側
版。登録先例そのもの）:
- trigger {when: {event: block, subject: self}, effect: [{op:
  cancel_attack}]}。block レコードの subject はブロッカーの ref
  （combat.py の block 宣言で t["target"]＝選ばれたブロッカーが
  subject になる。attacker は攻撃クリーチャー）。
- ブロック宣言がブロッカーをタップし、攻撃者は攻撃宣言でタップ済み
  のため、「両クリーチャーはタップしたまま」は追加の能力なしで満た
  される。cancel_attack は第682弾の battle_run の cancelled 判定で
  バトル自体を止める（dm06-032 と同一の経路）。

テスト上の注意:
- シナリオは自分のターン1の charge 決定から始まる。相手ターン1に
  T005（スピードアタッカー、W・ブレイカー、パワー3000）がプレイヤー
  へ攻撃し、ブロック決定で T1692 を選ぶ。
- タップ状態の照合はブロック回答の直後の advance() で取る（自分の
  ターン2の charge 決定時点ではターン開始アンタップが済んでいる）。
- ブロックしなかった対照では T005 が W・ブレイカーでシールドを2枚
  ブレイクする（シールド5→3）。
- 別のクリーチャー（T004、パワー3000）がブロックした対照では
  subject: self が発火せず、3000 同士の相打ちで両方墓地へ行く。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1692 = {
    "id": "T1692", "name": "不屈の使徒チーキ・クーレ型",
    "types": ["creature"], "civs": ["light"],
    "cost": 5, "power": 1000, "races": ["イニシエート"], "mana": 1,
    "text": "ブロッカー\nこのクリーチャーが攻撃をブロックしたとき、バトルは行われない。ただし、両クリーチャーはタップしたままである。\nこのクリーチャーは攻撃することができない。",
    "keywords": ["blocker", "cannot_attack"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "block", "subject": "self"},
         "effect": [{"op": "cancel_attack"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot710_parse():
    d = find(PROTO, "T1692")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1692
    parse_card(d, TABLES)


def test_pilot710_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1692)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot710_invalid_forms():
    bad = copy.deepcopy(FORM_T1692)
    bad["abilities"][0]["effect"][0]["op"] = "frobnicate_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1692)
    bad["abilities"][0]["when"]["event"] = "frobnicate_event"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player=0):
    """bz は共有ゾーンのため、プレイヤー別の列挙は e.bz_tops(p) で取る
    （e.zlist("bz", p) は両プレイヤー共通のリストを返す）。"""
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _tapped(e, defn, player=0):
    for c in e.bz_tops(player):
        if e.s.cards[c].defn == defn:
            return e.s.cards[c].tapped
    return None


def _run(rules, block_defn, opp_bz=("T005",), card_id="T1692", max_steps=400):
    """相手ターン1の T005 のプレイヤー攻撃に対し、block_defn でブロック
    する（None なら no_block）。自分のターン2（turn 3）の最初の決定で
    返し、ブロック直後の最初の決定時点の状態スナップショットも返す。
    攻撃者が2体いると、ブロック回答の直後に2体目の攻撃決定が来るため
    ターン2のままタップ状態を観測できる（1体だけだと次の決定が自分の
    ターン2の charge になり、アンタップ済みになってしまう）。"""
    e = setup(rules,
              {"bz": [card_id, "T004"], "shield": ["T001"] * 5},
              {"bz": list(opp_bz), "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    snapshot = None
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 3:
            return e, snapshot
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "attack" and e.s.active == 1 and not attacked:
            hit = next((i for i, k in enumerate(keys)
                        if k == "attack:T005:player"), None)
            assert hit is not None, keys
            e.answer([hit])
            attacked = True
            continue
        if kind == "attack":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "block":
            if block_defn is None:
                e.answer([keys.index("no_block")])
            else:
                hit = next((i for i, k in enumerate(keys)
                            if k.startswith(f"bz:{block_defn}:")), None)
                assert hit is not None, keys
                e.answer([hit])
            # ブロック回答直後の最初の決定でタップ状態を観測する。
            d2 = e.advance()
            assert d2 is not None, "ブロック後に決定が尽きた"
            snapshot = {
                "turn": e.s.turn,
                "attacker_tapped": _tapped(e, "T005", 1),
                "blocker_tapped": _tapped(e, block_defn, 0) if block_defn else None,
                "shields": len(e.zlist("shield", 0)),
            }
            if e.s.turn >= 3:
                return e, snapshot
            # d2 への回答（次の決定が残っている場合）。
            keys2 = [o["key"] for o in d2["options"]]
            if d2["kind"] == "charge":
                e.answer([keys2.index("pass")])
            elif d2["kind"] == "choose_shields":
                e.answer(list(range(d2["min"])))
            elif "pass" in keys2:
                e.answer([keys2.index("pass")])
            else:
                e.answer(list(range(d2.get("min", 0))))
            continue
        if kind == "choose_shields":
            e.answer(list(range(d["min"])))
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("ターン3に到達しなかった")


def test_pilot710_block_cancels_battle(rules):
    """T1692 がブロックするとバトルは行われず、両クリーチャーが
    タップしたまま場に残り、シールドは減らない。2体目の攻撃決定が
    ターン2のまま来るため、そこでタップ状態を観測できる。"""
    e, snapshot = _run(rules, "T1692", ("T005", "T005"))
    assert snapshot is not None
    assert snapshot["turn"] == 2, snapshot
    assert snapshot["attacker_tapped"] is True, snapshot
    assert snapshot["blocker_tapped"] is True, snapshot
    assert snapshot["shields"] == 5, snapshot
    assert _bz_defns(e, 0) == ["T1692", "T004"], _bz_defns(e, 0)
    assert _bz_defns(e, 1) == ["T005", "T005"], _bz_defns(e, 1)
    assert _defns(e, "graveyard", 0) == [], _defns(e, "graveyard", 0)
    assert _defns(e, "graveyard", 1) == [], _defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))


def test_pilot710_no_block_breaks_shields(rules):
    """ブロックしないと T005 が W・ブレイカーでシールドを2枚ブレイク
    する（誘発はブロック時のみ）。"""
    e, snapshot = _run(rules, None)
    assert snapshot is not None
    assert snapshot["shields"] == 5, snapshot
    assert _bz_defns(e, 0) == ["T1692", "T004"], _bz_defns(e, 0)
    assert _bz_defns(e, 1) == ["T005"], _bz_defns(e, 1)
    assert len(e.zlist("shield", 0)) == 3, len(e.zlist("shield", 0))


def test_pilot710_other_blocker_battles(rules):
    """T004 がブロックすると subject: self の誘発は発火せず、3000
    同士の相打ちで両方墓地へ行く。"""
    e, snapshot = _run(rules, "T004")
    assert snapshot is not None
    assert snapshot["shields"] == 5, snapshot
    assert _bz_defns(e, 0) == ["T1692"], _bz_defns(e, 0)
    assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
    assert _defns(e, "graveyard", 0) == ["T004"], _defns(e, "graveyard", 0)
    assert _defns(e, "graveyard", 1) == ["T005"], _defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 0)) == 5, len(e.zlist("shield", 0))
