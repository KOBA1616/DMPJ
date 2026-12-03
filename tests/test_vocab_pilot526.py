"""第526弾: source_restriction（効果の発生源による選択制限）

■ 家族の原文（2件）
- dm39-022 滅炎の精霊イロハス（光・コスト4）: S・トリガー。
  このクリーチャーは、火のクリーチャーに攻撃されない。
  火の呪文の効果によって、相手がバトルゾーンにある
  クリーチャーを選ぶ時、このクリーチャーを選ぶことはできない。
- dm36-s08 ディープ・パープルドラゴン（火・コスト7）:
  W・ブレイカー。水の呪文または水のクリーチャーの能力に
  よって、相手がバトルゾーンにあるクリーチャーを選ぶ時、
  このクリーチャーを選ぶことはできない。このクリーチャー
  または自分の他のクリーチャーがバトルゾーンから自分の
  手札に戻された時、自分の山札の上から１枚目を表向きにする。
  それが火のクリーチャーであれば、バトルゾーンに出してもよい。

■ 設計（新規語彙なし・既存部品の組み合わせ）
- 発生源で範囲を絞る「選ばれない」は第164弾の確立形:
  deny {action: be_chosen, other: <発生源フィルタ>}。
  other は選択の発生源（解決中のカード）に対して照合される
  （selectors.py の permits 呼び出し）。
  - イロハス型: other {types: [spell], civs: [fire]}。
    「攻撃されない」も同じ other の仕組みで
    {action: be_attacked, other: {civs: [fire]}}（第538弾型）。
  - パープル型: other {types: [spell, creature], civs: [water]}。
- バウンス誘発: when {event: move, from: bz, to: hand,
  subject: {owner: you, filter: {types: [creature]}}}（subject
  は自分自身も含む）。山札の上1枚は choose {from_top: 1,
  look: true} で束縛し、may＋move {to: bz, reason: put} で
  出す（choose＋look の骨格は dm23bd4-025 バルガライザーの
  先例。「出す」は play_free でなく move reason: put が正
  ——submit の reason 警告と第536弾の教訓による。出さなければ
  上に残る）。

■ プロト
- T1406 イロハス型（dm39-022 の写し）
- T1407 パープル型（dm36-s08 の写し）
"""

import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()


def test_parse():
    for tid in ("T1406", "T1407"):
        card = find(PROTO, tid)
        assert card is not None
        parse_card(card, TABLES)


def test_invalid_forms():
    card = find(PROTO, "T1406")
    bad = copy.deepcopy(card)
    bad["abilities"][0]["mod"]["deny"][0]["other"] = {"bogus_key": True}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(card)
    bad["abilities"][0]["mod"]["deny"][0]["action"] = "be_chosen_by_moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for tid in ("T1406", "T1407"):
        errs = list(v.iter_errors(find(PROTO, tid)))
        assert not errs, [str(e)[:200] for e in errs]


def _keys(d):
    return [o["key"] for o in d["options"]]


def _cid(e, player, defn):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _drive(e, cast=None, choose_defn=None, stop=None, log=None):
    """cast=(player, defn) を main で唱え、対象選択では
    choose_defn を含む選択肢を優先して選ぶ。yes_no は yes。"""
    for _ in range(600):
        if stop and stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if log is not None:
            log.append((e.s.turn, pl, kind, list(keys)))
        if kind == "main" and cast and pl == cast[0] \
                and f"play:{cast[1]}" in keys:
            e.answer([keys.index(f"play:{cast[1]}")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "block":
            idx = next((i for i, k in enumerate(keys)
                        if "no_block" in k or k == "pass"), None)
            e.answer([idx] if idx is not None else [0])
        elif kind == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
        elif choose_defn and kind not in ("main", "charge", "attack",
                                          "block", "pay_mana"):
            hit = [i for i, k in enumerate(keys) if choose_defn in k]
            if hit:
                e.answer([hit[0]])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def test_irohas_not_attacked_by_fire(rules):
    """イロハス型: 火のクリーチャーからは攻撃されず、
    水のクリーチャーからは攻撃される（permits で観測）。"""
    e = setup(rules,
              {"bz": ["T1406"]},
              {"bz": ["T277", "T009"]},
              seed=526)
    target = _cid(e, 0, "T1406")
    fire_atk = _cid(e, 1, "T277")
    water_atk = _cid(e, 1, "T009")
    assert e.permits(target, "be_attacked", fire_atk) is False
    assert e.permits(target, "be_attacked", water_atk) is True


def test_irohas_not_chosen_by_fire_spell(rules):
    """イロハス型: 火の呪文 T006 の対象に選べないが、
    水の呪文 T453 では選べる。"""
    e = setup(rules,
              {"bz": ["T1406", "T001"]},
              {"hand": ["T006"], "mana": ["T277"] * 3},
              seed=527)
    log = []
    _drive(e, cast=(1, "T006"), choose_defn="T001",
           stop=lambda e: _in_zone(e, "graveyard", 0, "T001"), log=log)
    picks = [ks for _, pl, k, ks in log
             if pl == 1 and any("T001" in key or "T1406" in key
                                for key in ks)]
    assert picks and any(any("T001" in key for key in ks) for ks in picks)
    assert all(not any("T1406" in key for key in ks) for ks in picks)
    assert _in_zone(e, "bz", 0, "T1406")
    e = setup(rules,
              {"bz": ["T1406", "T001"]},
              {"hand": ["T453"], "mana": ["T003", "T009", "T001", "T002"]},
              seed=528)
    log = []
    _drive(e, cast=(1, "T453"), choose_defn="T1406",
           stop=lambda e: _in_zone(e, "graveyard", 0, "T1406"), log=log)
    picks = [ks for _, pl, k, ks in log
             if pl == 1 and any("T1406" in key for key in ks)]
    assert picks
    assert _in_zone(e, "graveyard", 0, "T1406")


def test_purple_not_chosen_by_water_spell(rules):
    """パープル型: 水の呪文 T140（バウンス）の対象に選べないが、
    闇の呪文 T056（破壊）では選べる。"""
    e = setup(rules,
              {"bz": ["T1407", "T001"]},
              {"hand": ["T140"], "mana": ["T003", "T009", "T001"]},
              seed=529)
    log = []
    _drive(e, cast=(1, "T140"), choose_defn="T001",
           stop=lambda e: _in_zone(e, "hand", 0, "T001"), log=log)
    picks = [ks for _, pl, k, ks in log
             if pl == 1 and any("T001" in key or "T1407" in key
                                for key in ks)]
    assert picks and any(any("T001" in key for key in ks) for ks in picks)
    assert all(not any("T1407" in key for key in ks) for ks in picks)
    assert _in_zone(e, "bz", 0, "T1407")
    e = setup(rules,
              {"bz": ["T1407", "T001"]},
              {"hand": ["T056"], "mana": ["T082"] * 3},
              seed=530)
    log = []
    _drive(e, cast=(1, "T056"), choose_defn="T1407",
           stop=lambda e: _in_zone(e, "graveyard", 0, "T1407"), log=log)
    picks = [ks for _, pl, k, ks in log
             if pl == 1 and any("T1407" in key for key in ks)]
    assert picks
    assert _in_zone(e, "graveyard", 0, "T1407")


def _deck_top(e, player, defn):
    z = e.s.zones["deck"][player]
    cid = next(c for c in z if e.s.cards[c].defn == defn)
    z.remove(cid)
    z.insert(0, cid)


def test_purple_bounce_trigger_puts_fire_creature(rules):
    """パープル型: 自分のクリーチャーが手札に戻されると誘発し、
    山札の上の火のクリーチャー T277 を出せる。"""
    e = setup(rules,
              {"bz": ["T1407", "T001"], "deck": ["T277", "T001", "T001"]},
              {"hand": ["T140"], "mana": ["T003", "T009", "T001"]},
              seed=531)
    _deck_top(e, 0, "T277")
    _drive(e, cast=(1, "T140"), choose_defn="T001",
           stop=lambda e: _in_zone(e, "bz", 0, "T277"))
    assert _in_zone(e, "hand", 0, "T001")
    assert _in_zone(e, "bz", 0, "T277")


def test_purple_bounce_trigger_non_fire_stays(rules):
    """パープル型: 誘発時に山札の上が火でない場合は何も出ない
    （判別。場はパープル型だけに戻る）。"""
    e = setup(rules,
              {"bz": ["T1407", "T001"], "deck": ["T002", "T001", "T001"]},
              {"hand": ["T140"], "mana": ["T003", "T009", "T001"]},
              seed=532)
    _deck_top(e, 0, "T002")
    _drive(e, cast=(1, "T140"), choose_defn="T001",
           stop=lambda e: e.s.turn >= 3)
    assert _in_zone(e, "hand", 0, "T001")
    assert [e.s.cards[c].defn for c in e.bz_tops(0)] == ["T1407"]
