# -*- coding: utf-8 -*-
"""第922弾: dmex19-ms09 ジョギラスタ・ザ・ジョニーのマスターJGRとシールド置換。

選定（2026-12-19 再開、main 9d8358b 基点）:
- rejects 残り9件のうち dmex19-ms09。律速2点:
  (1) マスターJGR「シールドを1つ以上ブレイクする前に、GR召喚を2回する。
      その後、カードを2枚引いてもよい」。既存の break_before 誘発（第239弾）
      はシールド1枚ごとに発火するため、攻撃単位の集約が要る。本弾は
      mark scope: attack（_mark_key が攻撃番号で区切る）＋誘発の if 再評価
      で集約する。新規タイミング語彙は不要。
  (2) 「各ターンはじめて自分のシールドが1つ以上ブレイクされる時、かわりに
      このクリーチャーは相手のシールドを1つブレイクする」。公式Q&A
      （煌龍 サッヴァークとの対戦例）では、2枚ブレイク全体が置換され、
      自分のシールドは1枚もブレイクされず、相手のシールドが1つブレイク
      される。move バンドルの置換相談は instead の mark より先に全件へ
      届くため、instead 側を攻撃単位 mark で守って相手ブレイクを1回に
      絞る。「はじめて」のタイミングは置換されても到来したことになる
      （置換効果の原則）ため、turn 単位 mark は instead で付ける。
      相手のシールドが無い場合は置換の対象が無いので適用しない
      （if に exists を含める。公式Q&Aに明示が無い点の判断）。
  あわせて公式Q&A 33077: 置換によるブレイクでもマスターJGRは使える
  （このクリーチャー自身がブレイクするため）。op break の breaker 帰属で
  break_before が発火することを固定する。
- バトル勝利時のGR召喚＋ドローは battle_win 誘発＋GR定型（第919弾）。

設計:
- proto T2068（T・ブレイカー相当 breaks: 3、battle_win 誘発、break_before
  集約誘発、シールド置換）。GRクリーチャーは T2051（第919弾）。
  実カード dmex19-ms09 は提出ラウンド839で登録する（マッハファイターと
  スピードアタッカーは partial の既存表現をそのまま使う）。
- テスト: (1) T・ブレイカー攻撃でJGRは1回だけ（GR2体＋2ドロー）。
  (2) ブロックされればJGR不発。(3) 同ターン2体目の攻撃でJGR再発火。
  (4) 置換: 自分のシールド3枚は無事、相手シールド-1、置換ブレイクで
  JGR発火。(5) 同ターン2回目のブレイクは置換されない。
  (6) 相手シールド0なら置換不適用。(7) バトル勝利でGR召喚＋ドロー。

結論:
- proto T2068。次の番号: パイロット923／プロト T2069。
- エンジン変更なし（既存語彙のみ）。Rust 同期は不要。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

GR = {"op": "move", "select": {"zone": "gr", "owner": "you", "from_top": 1},
      "to": "bz", "reason": "summon"}

FORMS = {
    "T2068": {"id": "T2068", "name": "試験・マスターJGR獣",
              "types": ["creature"], "civs": ["water"], "cost": 5,
              "power": 6000, "races": ["テスト"], "keywords": ["triple_breaker"],
              "text": "このクリーチャーがバトルに勝った時、GR召喚する。その後、カードを1枚引いてもよい。／マスターJGR：このクリーチャーがシールドを1つ以上ブレイクする前に、GR召喚を2回する。その後、カードを2枚引いてもよい。／各ターンはじめて自分のシールドが1つ以上ブレイクされる時、かわりにこのクリーチャーは相手のシールドを1つブレイクする。",
              "abilities": [
                  {"kind": "trigger", "when": {"event": "battle_win", "subject": "self"},
                   "effect": [GR, {"op": "may", "body": [{"op": "draw", "count": 1}]}]},
                  {"kind": "trigger", "when": {"event": "break_before", "subject": "self"},
                   "if": {"not": {"marked": {"name": "t2068_jgr", "scope": "attack"}}},
                   "effect": [{"op": "mark", "name": "t2068_jgr", "scope": "attack"},
                              GR, GR, {"op": "may", "body": [{"op": "draw", "count": 2}]}]},
                  {"kind": "replace",
                   "when": {"event": "move", "from": "shield", "to": "hand",
                            "reason": "break", "subject": {"owner": "you"}},
                   "if": {"all": [{"not": {"marked": "t2068_first_break"}},
                                  {"exists": {"zone": "shield", "owner": "opp"}}]},
                   "instead": [{"op": "mark", "name": "t2068_first_break"},
                               {"op": "if",
                                "cond": {"not": {"marked": {"name": "t2068_rbreak", "scope": "attack"}}},
                                "then": [{"op": "mark", "name": "t2068_rbreak", "scope": "attack"},
                                         {"op": "break", "player": "opp", "count": 1}]}]}]},
    "T2069": {"id": "T2069", "name": "試験・Tブレイカー獣",
              "types": ["creature"], "civs": ["fire"], "cost": 5,
              "power": 5000, "races": ["テスト"], "keywords": ["triple_breaker"],
              "text": ""},
}


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _answer(e, d, st):
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "main":
        e.answer([keys.index("pass")]) if "pass" in keys else e.answer([])
    elif k == "pay_mana":
        e.answer([0])
    elif k == "yes_no":
        e.answer([keys.index("yes")])
    elif k == "attack":
        want = st.get("attack_keys") or []
        hit = [key for key in want if key in keys]
        if hit:
            want.remove(hit[0])
            e.answer([keys.index(hit[0])])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "block":
        if st.get("block") and "no_block" in keys:
            idx = [j for j, key in enumerate(keys) if key != "no_block"]
            e.answer(idx[:1])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, maxn=2000):
    for _ in range(maxn):
        if e.s.result is not None:
            return "result"
        if stop and stop(e):
            return "stop"
        d = e.advance()
        if d is None:
            return "done"
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


def _to_p0_turn2(e, st):
    """p0 の2ターン目（攻撃可能）まで進める。"""
    _drive(e, st, stop=lambda e_: e_.s.turn >= 3 and e_.s.active == 0)


# ---------- 形 ----------

def test_pilot922_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot922_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot922_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot922_bad_forms_rejected():
    bad = copy.deepcopy(FORMS["T2068"])
    bad["types"] = ["bogus"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- マスターJGR ----------

def test_jgr_once_per_attack(rules):
    """T・ブレイカー（3枚ブレイク）でもJGRは1回: GR2体＋2ドロー。"""
    e = setup(rules, {"bz": ["T2068"], "gr": ["T2051"] * 4,
                      "shield": ["T001"] * 3},
              {"shield": ["T001"] * 3}, seed=922)
    st = {"attack_keys": []}
    _to_p0_turn2(e, st)
    hand_before = len(_defns(e, "hand", 0))
    st["attack_keys"] = ["attack:T2068:player"]
    _drive(e, st, stop=lambda e_: len(_defns(e_, "shield", 1)) == 0
           and _defns(e_, "bz", 0).count("T2051") == 2
           and len(_defns(e_, "hand", 0)) == hand_before + 2)
    assert _defns(e, "bz", 0).count("T2051") == 2
    assert len(_defns(e, "hand", 0)) == hand_before + 2


def test_jgr_not_on_block(rules):
    """ブロックされたら break_before は発火せず、JGRも不発。"""
    e = setup(rules, {"bz": ["T2068"], "gr": ["T2051"] * 4,
                      "shield": ["T001"] * 3},
              {"bz": ["T004"], "shield": ["T001"] * 3}, seed=922)
    st = {"attack_keys": [], "block": True}
    _to_p0_turn2(e, st)
    st["attack_keys"] = ["attack:T2068:player"]
    _drive(e, st, stop=lambda e_: "T004" in _defns(e_, "graveyard", 1))
    assert _defns(e, "bz", 0).count("T2051") == 1  # バトル勝利のGR召喚のみ
    assert len(_defns(e, "shield", 1)) == 3


def test_jgr_refires_next_attack(rules):
    """同ターン2体目の攻撃ではJGRが再発火する（攻撃単位の区切り）。"""
    e = setup(rules, {"bz": ["T2068", "T2068"], "gr": ["T2051"] * 6,
                      "shield": ["T001"] * 3},
              {"shield": ["T001"] * 5}, seed=922)
    st = {"attack_keys": []}
    _to_p0_turn2(e, st)
    st["attack_keys"] = ["attack:T2068:player", "attack:T2068:player"]
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 0).count("T2051") == 4)
    assert len(_defns(e, "shield", 1)) == 5 - 3 - 2  # 2体目が残り2枚をブレイク


# ---------- シールド置換 ----------

def _setup_defense(rules, opp_bz, opp_shields=3, my_shields=5):
    e = setup(rules, {"bz": ["T2068"], "gr": ["T2051"] * 4,
                      "shield": ["T001"] * my_shields},
              {"bz": opp_bz, "shield": ["T001"] * opp_shields}, seed=922)
    st = {"attack_keys": []}
    _drive(e, st, stop=lambda e_: e_.s.active == 1 and e_.s.turn == 2)
    return e, st


def test_shield_replace_whole_break(rules):
    """相手のT・ブレイカーの3枚ブレイク全体が置換される: 自分のシールドは
    無事、相手のシールドが1つブレイクされ、置換ブレイクでJGRも発火する。"""
    e, st = _setup_defense(rules, ["T2069"])
    st["attack_keys"] = ["attack:T2069:player"]
    _drive(e, st, stop=lambda e_: len(_defns(e_, "shield", 1)) == 2)
    assert len(_defns(e, "shield", 0)) == 5
    assert _defns(e, "bz", 0).count("T2051") == 2


def test_shield_replace_once_per_turn(rules):
    """同ターン2回目のブレイクは置換されず、自分のシールドがブレイクされる。"""
    e, st = _setup_defense(rules, ["T2069", "T2069"])
    st["attack_keys"] = ["attack:T2069:player", "attack:T2069:player"]
    _drive(e, st, stop=lambda e_: len(_defns(e_, "shield", 0)) == 2)
    assert len(_defns(e, "shield", 1)) == 2  # 置換ブレイクは1回だけ


def test_shield_replace_needs_opp_shield(rules):
    """相手のシールドが無ければ置換は適用されず、自分のシールドが
    ブレイクされる。"""
    e, st = _setup_defense(rules, ["T2069"], opp_shields=0, my_shields=3)
    st["attack_keys"] = ["attack:T2069:player"]
    _drive(e, st, stop=lambda e_: len(_defns(e_, "shield", 0)) == 0)
    assert _defns(e, "bz", 0).count("T2051") == 0


# ---------- バトル勝利 ----------

def test_battle_win_gr_summon(rules):
    """バトルに勝つとGR召喚して1枚引ける。"""
    e = setup(rules, {"bz": ["T2068"], "gr": ["T2051"] * 2,
                      "shield": ["T001"] * 3},
              {"bz": ["T001"], "shield": ["T001"] * 3}, seed=922)
    st = {"attack_keys": []}
    _to_p0_turn2(e, st)
    for c in e.zlist("bz", 1):
        if e.s.cards[c].controller == 1:
            e.s.cards[c].tapped = True
    hand_before = len(_defns(e, "hand", 0))
    st["attack_keys"] = ["attack:T2068:T001"]
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 0).count("T2051") == 1
           and len(_defns(e_, "hand", 0)) >= hand_before + 1)
    assert "T001" in _defns(e, "graveyard", 1)
    assert _defns(e, "bz", 0).count("T2051") == 1
    assert len(_defns(e, "hand", 0)) >= hand_before + 1
