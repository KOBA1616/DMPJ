"""第527弾: dg_field（DGフィールド）。

対象は rejects の pure gap 家族 dg_field の2件:
- dm26ex3-041 DG-パルテノン ～龍の創り出される地～
  （ゼロ・コスト2）: 出た時1ドロー＋「プレイヤーは、各ターン、
  クリーチャーを3体まで／呪文を3回までしか出せない／唱えられない」
- dmrp02-002 プランDG（ゼロ・コスト6）: 自分のターンの終わりに
  山札の上1枚を表向きにして手札に加え、それよりコストが小さい
  クリーチャーを手札から出してもよい。出さなければ自分の
  シールドを1つ墓地に置く

設計:
- フィールドは既存の types: [field]（D2フィールド／
  ヒストリック・フィールドの登録先例 dm23ex2-056 等）。
  partial の types が [] のプランDGも [field] にそろえる。
- 出場／詠唱の回数制限は既存の常在型キー enter_limit
  （第452弾）／cast_limit（第261弾）だが、どちらも「相手は」型
  （相手のバトルゾーンからだけ読む）専用だった。パルテノンは
  「プレイヤーは」型＝両プレイヤーにかかるため、エンジン拡張
  として dict に任意キー both: true を追加した:
  defs は {count: int, both?: bool} を受理し、turn.py の
  _enter_limit / _cast_limit は自陣営の常在型でも both の
  ものだけを読む（相手型の既存挙動は不変）。schema は
  cast_limit / enter_limit の値が無型（{}）のため変更なし
  （card.schema.json 再生成で差分なしを確認済み）。
- プランDG のターン終了誘発: when {event: turn_end}＋
  if {is_turn: you}（確立形）。山札の上1枚は choose
  {from_top: 1, look: true} で束縛→ move to: hand
  reason: put で加え（as: t で再束縛）、「それよりコストが
  小さい」は filter の cost_le に {sum: [{cost_of: t},
  {mul: [-1, 1]}]}（= cost_of − 1）を渡す。may＋move
  {to: bz, reason: put, as: played} で出し、「出さなければ」は
  if {not: {exists: {ref: played}}} で自分のシールド1枚を
  move to: graveyard reason: put。
"""

from pathlib import Path

import jsonschema
import pytest
import yaml

from dmsim.cards import schema
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules
from tests.conftest import setup

rules = load_rules()
TABLES = load_tables()
SCHEMA = schema.build()
T = rules.cards
PROTO = {c["id"]: c for c in yaml.safe_load(
    (Path(__file__).resolve().parents[1]
     / "data/cards/proto.yaml").read_text(encoding="utf-8"))["cards"]}


def _keys(d):
    return [o["key"] for o in d["options"]]


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def test_parse_pilot527_protos():
    for tid in ("T1408", "T1409"):
        assert tid in T
        jsonschema.validate(PROTO[tid], SCHEMA)


def test_both_flag_validation():
    base = {"id": "X527", "name": "x", "types": ["creature"],
            "civs": ["fire"], "cost": 3, "power": 1000}
    for key in ("enter_limit", "cast_limit"):
        ok = dict(base, abilities=[{"kind": "static",
                                    key: {"count": 3, "both": True}}])
        parse_card(ok, TABLES)
        bad = dict(base, abilities=[{"kind": "static",
                                     key: {"count": 3, "both": "yes"}}])
        with pytest.raises(DefError):
            parse_card(bad, TABLES)
        bad2 = dict(base, abilities=[{"kind": "static",
                                      key: {"count": -1}}])
        with pytest.raises(DefError):
            parse_card(bad2, TABLES)


def test_parthenon_limits_apply_to_both_players():
    """両プレイヤーに cast_limit 3 がかかり、出場制限も
    自分のターンに自分へ効く。フィールドが無ければ制限なし。"""
    e = setup(rules, {"bz": ["T1408"]}, {}, seed=533)
    assert e._cast_limit(0) == 3
    assert e._cast_limit(1) == 3
    assert e._enter_limit(0) == 3      # 自分のターン（先攻）
    e2 = setup(rules, {}, {}, seed=533)
    assert e2._cast_limit(0) is None
    assert e2._cast_limit(1) is None
    assert e2._enter_limit(0) is None


def _drive(e, stop, play_defn=None, log=None):
    plays = 0
    for _ in range(600):
        if stop(e):
            return plays
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if log is not None:
            log.append((e.s.turn, d.get("player"), kind, list(keys)))
        if kind == "main" and play_defn \
                and f"play:{play_defn}" in keys:
            e.answer([keys.index(f"play:{play_defn}")])
            plays += 1
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
        elif kind not in ("main", "charge", "attack", "block",
                          "pay_mana"):
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def test_parthenon_self_enter_limit_behavioral():
    """置いた側自身も1ターンに3体まで: 手札の T001 を
    4体出そうとしても、メインの選択肢から4体目が消える。"""
    log = []
    e = setup(rules, {"bz": ["T1408"], "hand": ["T001"] * 4,
                      "mana": ["T001"] * 8}, {}, seed=534)
    plays = _drive(e, stop=lambda e: e.s.turn >= 2,
                   play_defn="T001", log=log)
    assert plays == 3
    assert len([c for c in e.bz_tops(0)
                if e.s.cards[c].defn == "T001"]) == 3
    # 4体目はマナが足りていた（8マナ中2残り・コスト2）のに
    # 出せなかった: 手札に残ったままであること
    assert _in_zone(e, "hand", 0, "T001")


def test_parthenon_cip_draw():
    """フィールドを出すと1枚引く（手札は出す -1 と引く +1 で
    元の枚数に戻る）。"""
    e = setup(rules, {"hand": ["T1408"], "mana": ["T001", "T003"],
                      "deck": ["T001"] * 5}, {}, seed=535)
    before = len(e.zlist("hand", 0))
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, "T1408")
           and len(e.zlist("hand", 0)) == before,
           play_defn="T1408")
    assert _in_zone(e, "bz", 0, "T1408")
    assert len(e.zlist("hand", 0)) == before


def _deck_top(e, player, defn):
    z = e.s.zones["deck"][player]
    cid = next(c for c in z if e.s.cards[c].defn == defn)
    z.remove(cid)
    z.insert(0, cid)


def test_plan_puts_cheaper_creature():
    """ターン終了時: 上の T397（コスト7）を手札に加え、
    それより安い T277（コスト2）を手札から出す。
    シールドは減らない。"""
    e = setup(rules, {"bz": ["T1409"], "hand": ["T277"],
                      "deck": ["T397", "T001", "T001"]}, {}, seed=536)
    _deck_top(e, 0, "T397")
    shields = len(e.zlist("shield", 0))
    _drive(e, stop=lambda e: e.s.turn >= 2)
    assert _in_zone(e, "hand", 0, "T397")
    assert _in_zone(e, "bz", 0, "T277")
    assert len(e.zlist("shield", 0)) == shields


def test_plan_shield_to_graveyard_when_nothing_put():
    """出せるクリーチャーが無ければ（上は T001 コスト2、
    手札の T277 もコスト2で「より小さい」を満たさない）、
    自分のシールド1枚が墓地に置かれる。"""
    e = setup(rules, {"bz": ["T1409"], "hand": ["T277"],
                      "deck": ["T001", "T001", "T001"]}, {}, seed=537)
    _deck_top(e, 0, "T001")
    shields = len(e.zlist("shield", 0))
    _drive(e, stop=lambda e: e.s.turn >= 2)
    assert _in_zone(e, "hand", 0, "T001")
    assert not _in_zone(e, "bz", 0, "T277")
    assert len(e.zlist("shield", 0)) == shields - 1
    assert len(e.zlist("graveyard", 0)) >= 1
