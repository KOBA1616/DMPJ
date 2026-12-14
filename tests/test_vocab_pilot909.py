# -*- coding: utf-8 -*-
"""第909弾: oni_time（鬼タイム条件の上書き）。

選定（rejects 612件を再センサス、HEAD 9ed197d6 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、
  dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4。pure-1行595件、多重18件。
- 却下継続: final_revolution_game_used（dm26rp2-dm001、革命チェンジ＋
  ターン終了時マナ＋召喚＋極限ファイナル革命の複合で重い）、spell_counter
  （dmex19-m37、第908弾で実施済み・ラウンド826待ち）、copy_abilities、
  master_j_tornado、king_cell、venue_reference、ignore_spell_effects＋
  infinite_cost_power、ore_evolution、look_replacement、multicolor_mana_buso、
  soul_evolution、enters_replacement、wd_field、double_power、
  battle_power_external_count、janken_text_filter、extra_turn_restriction、
  super_s_back、forbidden、puzzle、win_replacement_grandchild、
  discard_replacement_summon、jigoku_henrei、wondouble、ninja_k、master_gods、
  distinct_soul_count_condition、activate_when_can_attack、
  holy_field_grant_unspecified、opponent_chooses_unused_mode、
  ddd_conditional_grant、janken 系（partial 空）、
  s_class_invasion_hyperdimensional、choujigen_shoukan、
  revenge_chance_hyperdimensional、reversal_strike_hyperdimensional
  （超次元つき）、real_world_weather_condition（現実の天気予報で表せない）、
  sst_as_if_no_shield（text/partial なし）。

設計（新規語彙＋最小エンジン修正）:
- 対象 dmex10-024「デモニオの鬼時計」（pure 1）。公式文: このターン、自分と
  相手のシールドの数が合計６つ以下であるかのように、自分の「鬼タイム」能力を
  使う。カードを１枚引く。
- 鬼タイム自体は登録済みカードで cmp 式の確立形として実装済み（sum(count
  shield you, count shield opp) <= 6）。converted 全数スキャンでこの形は
  47件すべて鬼タイム条件で、他の用途の同形 cmp は0件。必要なのは「このターン、
  条件を満たすものとして使う」上書き旗だけ。
- 新 op `oni_time {player?}`（@op 登録で defs 検証→schema 生成へ自動反映）:
  turn_counters に `oni_time:<player>` を立てる（既定 you）。turn_counters
  は各ターン開始時にリセットされる（turn.py st_start）ため「このターン」の
  期限と一致。
- selectors.py eval_cond の cmp 分岐: cmp が鬼タイム形（sum の順序不問）で、
  かつ turn_counters に `oni_time:<env['you']>` が立っていれば True を返す。
  static の if／trigger の if／op:if の cond／free_if／コスト軽減の if は
  すべて eval_cond 経由のため、1箇所のフックで全経路に及ぶ。旗はプレイヤー
  ごとに鍵を分けるため相手の鬼タイム能力には及ばない。非鬼タイムのシールド数
  cmp（単独 count 形）にも及ばない。
- 範囲外として記録: op_cast_face 経由の呪文面の唱えは h_play の execute
  ゲートを通らない（第902・905・906・907・908弾と同じ限定。oni_time とは
  別経路）。Rust は従来どおり stale（_simple_effect のホワイトリストに
  oni_time が無いため呪文は非 plain → Python へフォールバック）。

テスト設計の罠:
- 既定のシールドは各5枚で合計10枚（>6）。対照は素のまま、活性化は呪文を
  唱えて確かめる。
- ターン1にドローはないため手札枚数は正確に数えられる。
- pay_mana は選択肢が1通りなら決定を出さない（core.py:1341）。無料召喚の
  確かめはタップ済みマナの枚数で行う（呪文分3枚のままなら無料）。
- 多色呪文の支払いには各文明のマナが1枚以上要る（第907・908弾の罠と同系）。
  T1989（闇/火・コスト3）のマナは闇2＋火1で用意すること。闇だけでは
  _play_options に出ず、main が pass 1択で自動回答されてしまう。
- 選択肢が pass 1択の main は決定として出ないため、無料召喚の対照は main
  決定の観測ではなく _play_options の直接確認で行う。
- 解決後の main/attack は pass だけになり決定として出ないため、ドライバは
  ターンが進んだら戻る形にすること（第905弾の _play と同じ止め方）。
- bz は共有ゾーンのため所有者（controller）で絞ること。

次の番号: パイロット910 / プロト T1996。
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

ONI_TIME_CMP = {"cmp": [{"sum": [{"count": {"zone": "shield", "owner": "you"}},
                                {"count": {"zone": "shield", "owner": "opp"}}]},
                        "<=", 6]}

TEXT_909 = ("このターン、自分と相手のシールドの数が合計６つ以下であるかのように、自分の「鬼タイム」能力を使う。\n"
            "カードを１枚引く。")

FORM_1989 = {
    "id": "T1989", "name": "試験・鬼時計型",
    "types": ["spell"], "civs": ["darkness", "fire"], "cost": 3, "mana": 1,
    "races": ["鬼札王国"], "text": TEXT_909,
    "spell": [{"op": "oni_time"}, {"op": "draw", "count": 1}],
}

FORM_1990 = {
    "id": "T1990", "name": "試験・鬼タイム常在型",
    "types": ["creature"], "civs": ["darkness"], "cost": 3, "mana": 1,
    "power": 2000, "races": ["テスト"],
    "text": "鬼タイム ：自分と相手のシールドの数が合計６つ以下なら、このクリーチャーのパワーを+4000し、「W・ブレイカー」を与える。",
    "abilities": [{"kind": "static", "affects": "self",
                   "if": copy.deepcopy(ONI_TIME_CMP),
                   "mod": {"power": 4000, "grant": ["double_breaker"]}}],
}

FORM_1991 = {
    "id": "T1991", "name": "試験・鬼タイム無料召喚型",
    "types": ["creature"], "civs": ["darkness"], "cost": 5, "mana": 1,
    "power": 3000, "races": ["テスト"],
    "text": "鬼タイム：自分と相手のシールドの数が合計６つ以下なら、このクリーチャーをコストを支払わずに召喚してもよい。",
    "free_if": copy.deepcopy(ONI_TIME_CMP),
}

FORM_1992 = {
    "id": "T1992", "name": "試験・鬼タイム出た時ドロー型",
    "types": ["creature"], "civs": ["darkness"], "cost": 2, "mana": 1,
    "power": 2000, "races": ["テスト"],
    "text": "このクリーチャーがバトルゾーンに出た時、自分と相手のシールドの数が合計６つ以下なら、カードを１枚引く。",
    "abilities": [{"kind": "trigger",
                   "when": {"event": "move", "to": "bz", "subject": "self"},
                   "if": copy.deepcopy(ONI_TIME_CMP),
                   "effect": [{"op": "draw", "count": 1}]}],
}

FORM_1993 = {
    "id": "T1993", "name": "試験・鬼タイム常在型（相手側）",
    "types": ["creature"], "civs": ["darkness"], "cost": 3, "mana": 1,
    "power": 2000, "races": ["テスト"],
    "text": "鬼タイム ：自分と相手のシールドの数が合計６つ以下なら、このクリーチャーのパワーを+4000し、「W・ブレイカー」を与える。",
    "abilities": [{"kind": "static", "affects": "self",
                   "if": copy.deepcopy(ONI_TIME_CMP),
                   "mod": {"power": 4000, "grant": ["double_breaker"]}}],
}

FORM_1994 = {
    "id": "T1994", "name": "試験・闇マナ役",
    "types": ["creature"], "civs": ["darkness"], "cost": 2, "mana": 1,
    "power": 1000, "races": ["テスト"], "text": "",
}

FORM_1995 = {
    "id": "T1995", "name": "試験・シールド数条件対照型",
    "types": ["creature"], "civs": ["darkness"], "cost": 2, "mana": 1,
    "power": 2000, "races": ["テスト"],
    "text": "自分のシールドが２つ以下なら、このクリーチャーのパワーを+1000する。",
    "abilities": [{"kind": "static", "affects": "self",
                   "if": {"cmp": [{"count": {"zone": "shield", "owner": "you"}}, "<=", 2]},
                   "mod": {"power": 1000}}],
}

FORM_1996 = {
    "id": "T1996", "name": "試験・火マナ役",
    "types": ["creature"], "civs": ["fire"], "cost": 2, "mana": 1,
    "power": 1000, "races": ["テスト"], "text": "",
}

FORMS = {"T1989": FORM_1989, "T1990": FORM_1990, "T1991": FORM_1991,
         "T1992": FORM_1992, "T1993": FORM_1993, "T1994": FORM_1994,
         "T1995": FORM_1995, "T1996": FORM_1996}


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _cid(e, defn, p):
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].controller == p)


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _play_many(e, pids, player=0, limit=800):
    """player が pids を順に main で実行する（第907弾の _play と同形）。
    全て実行し終えて次の main/attack 決定が出たら (d, seen_kinds) を返す。
    ターンが進んだら (None, seen_kinds) を返す。"""
    seen = []
    idx = 0
    start_turn = e.s.turn
    for _ in range(limit):
        if idx >= len(pids) and e.s.turn != start_turn:
            return None, seen
        d = e.advance()
        if d is None:
            return None, seen
        seen.append(d["kind"])
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
            continue
        if idx < len(pids) and d["kind"] == "main" and d["player"] == player:
            # 無料実行のキーは play:<id>:free（:free 付きを優先する）。
            cands = [k for k in keys
                     if k == f"play:{pids[idx]}"
                     or k.startswith(f"play:{pids[idx]}:")]
            if cands:
                free = [k for k in cands if k.endswith(":free")]
                e.answer([keys.index(free[0] if free else cands[0])])
                idx += 1
                continue
        if d["kind"] == "pay_mana":
            e.answer([0])
            continue
        if idx >= len(pids) and d["kind"] in ("main", "attack") \
                and e.s.turn == start_turn:
            return d, seen
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("play did not settle")


def _advance_to_next_turn(e, limit=800):
    """次のターンが始まるまで進める（自分の main/attack は pass）。
    選択肢が pass 1択の main は決定として出ないため、相手の main 決定を
    待つ形では止まれない（p1 に出すものが無ければ main は自動 pass）。
    ターン開始時に turn_counters はリセット済み。"""
    start_turn = e.s.turn
    for _ in range(limit):
        d = e.advance()
        if d is None:
            raise AssertionError("game ended before next turn")
        keys = [o["key"] for o in d["options"]]
        if e.s.turn != start_turn:
            return d
        if d["kind"] == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
            continue
        if d["kind"] == "pay_mana":
            e.answer([0])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no next turn")


# ---------- 形 ----------

def test_pilot909_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot909_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot909_form_matches_json_schema():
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


def test_pilot909_oni_time_op_validation():
    """oni_time は player 省略可・you/opp のみ。未知の引数・不正な player は拒否。"""
    ok = copy.deepcopy(FORM_1989)
    ok["spell"] = [{"op": "oni_time", "player": "opp"},
                   {"op": "draw", "count": 1}]
    assert parse_card(ok, TABLES) is not None
    bad_player = copy.deepcopy(FORM_1989)
    bad_player["spell"] = [{"op": "oni_time", "player": "foo"}]
    with pytest.raises(DefError):
        parse_card(bad_player, TABLES)
    bad_arg = copy.deepcopy(FORM_1989)
    bad_arg["spell"] = [{"op": "oni_time", "count": 1}]
    with pytest.raises(DefError):
        parse_card(bad_arg, TABLES)


# ---------- 実挙動 ----------

def test_pilot909_oni_time_off_by_default(rules):
    """呪文無し・シールド合計10枚では鬼タイムは働かない（power 2000、
    W・ブレイカー無し。非鬼タイムの対照 T1995 も power 2000）。"""
    e = setup(rules, {"bz": ["T1990", "T1995"]}, {}, seed=909)
    assert e.chars(_cid(e, "T1990", 0))["power"] == 2000
    assert "double_breaker" not in e.chars(_cid(e, "T1990", 0))["keywords"]
    assert e.chars(_cid(e, "T1995", 0))["power"] == 2000


def test_pilot909_oni_time_spell_activates_static(rules):
    """鬼時計を唱えるとこのターンは鬼タイムが働く（power 6000＋
    W・ブレイカー。ドロー1枚で手札は T001。呪文は墓地へ）。"""
    e = setup(rules, {"bz": ["T1990"], "hand": ["T1989"],
                      "mana": ["T1994", "T1994", "T1996"]}, {}, seed=909)
    _, seen = _play_many(e, ["T1989"])
    assert e.chars(_cid(e, "T1990", 0))["power"] == 6000
    assert "double_breaker" in e.chars(_cid(e, "T1990", 0))["keywords"]
    assert _zone_defns(e, "hand", 0) == ["T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T1989"]
    assert _tapped_mana(e, 0) == 3


def test_pilot909_oni_time_free_summon(rules):
    """鬼時計の後、鬼タイムの無料召喚が使える（T1991 が場へ。タップ済み
    マナは呪文分3枚のまま＝追加の支払い無し）。"""
    e = setup(rules, {"hand": ["T1989", "T1991"],
                      "mana": ["T1994", "T1994", "T1996"]}, {}, seed=909)
    _play_many(e, ["T1989", "T1991"])
    assert _zone_defns(e, "bz", 0) == ["T1991"]
    assert _tapped_mana(e, 0) == 3


def test_pilot909_oni_time_free_summon_control(rules):
    """呪文無しでは鬼タイムの無料召喚は使えない（_play_options に
    play:T1991 が無い。選択肢が pass 1択の main は決定として出ないため、
    駆動ではなく直接確認する）。"""
    e = setup(rules, {"hand": ["T1991"],
                      "mana": ["T1994", "T1994", "T1996"]}, {}, seed=909)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1991" not in keys
    assert not any(k.startswith("play:T1991") for k in keys)


def test_pilot909_oni_time_trigger(rules):
    """鬼時計の後に出た鬼タイム誘発は解決する（出た時ドローで手札は
    T001 が2枚）。"""
    e = setup(rules, {"hand": ["T1989", "T1992"],
                      "mana": ["T1994", "T1994", "T1996", "T1992", "T1992", "T1992"]},
              {}, seed=909)
    _play_many(e, ["T1989", "T1992"])
    assert _zone_defns(e, "bz", 0) == ["T1992"]
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]


def test_pilot909_oni_time_trigger_control(rules):
    """呪文無しでは鬼タイムの出た時誘発は解決しない（ドロー無し）。"""
    e = setup(rules, {"hand": ["T1992"], "mana": ["T1992", "T1992"]},
              {}, seed=909)
    _play_many(e, ["T1992"])
    assert _zone_defns(e, "bz", 0) == ["T1992"]
    assert _zone_defns(e, "hand", 0) == []


def test_pilot909_oni_time_opponent_not_affected(rules):
    """相手の鬼タイム能力には及ばない（自分の T1990 は power 6000、
    相手の T1993 は power 2000 のまま）。"""
    e = setup(rules, {"bz": ["T1990"], "hand": ["T1989"],
                      "mana": ["T1994", "T1994", "T1996"]},
              {"bz": ["T1993"]}, seed=909)
    _play_many(e, ["T1989"])
    assert e.chars(_cid(e, "T1990", 0))["power"] == 6000
    assert e.chars(_cid(e, "T1993", 1))["power"] == 2000


def test_pilot909_oni_time_other_shield_cmp_unaffected(rules):
    """非鬼タイムのシールド数 cmp には及ばない（T1995 は power 2000
    のまま）。"""
    e = setup(rules, {"bz": ["T1995"], "hand": ["T1989"],
                      "mana": ["T1994", "T1994", "T1996"]}, {}, seed=909)
    _play_many(e, ["T1989"])
    assert e.chars(_cid(e, "T1995", 0))["power"] == 2000


def test_pilot909_oni_time_expires_next_turn(rules):
    """鬼タイムの上書きはこのターン限り（相手ターンのはじめには旗が
    消え、T1990 は power 2000 に戻る）。"""
    e = setup(rules, {"bz": ["T1990"], "hand": ["T1989"],
                      "mana": ["T1994", "T1994", "T1996"]}, {}, seed=909)
    _play_many(e, ["T1989"])
    assert e.chars(_cid(e, "T1990", 0))["power"] == 6000
    _advance_to_next_turn(e)
    assert e.s.turn == 2
    assert "oni_time:0" not in e.s.turn_counters
    assert e.chars(_cid(e, "T1990", 0))["power"] == 2000
