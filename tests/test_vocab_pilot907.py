# -*- coding: utf-8 -*-
"""第907弾: trigger_negation（誘発の否認）。

選定（rejects 613件を再センサス、HEAD 3f7b8a9d 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、
  dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4。pure-1行595件、多重18件。
- 却下継続: oni_time（dmex10-024、鬼タイム機構そのものが未実装で converted /
  dmsim 内に言及0件のため実装が前提）、final_revolution_game_used
  （dm26rp2-dm001、革命チェンジ＋ターン終了時マナ＋召喚＋極限ファイナル革命の
  複合で重い）、spell_counter（dmex19-m37、partial null。execute 置換形＋
  動的コスト一致の破棄コストで書ける見込みはあるが、partial 無しで全体を
  1から組むため本弾では見送り）、copy_abilities、master_j_tornado、
  king_cell、venue_reference、ignore_spell_effects＋infinite_cost_power、
  ore_evolution、look_replacement、multicolor_mana_buso、soul_evolution、
  enters_replacement、wd_field、double_power、battle_power_external_count、
  janken_text_filter、extra_turn_restriction、super_s_back、forbidden、puzzle、
  win_replacement_grandchild、discard_replacement_summon、jigoku_henrei、
  wondouble、ninja_k、master_gods、distinct_soul_count_condition、
  activate_when_can_attack、holy_field_grant_unspecified、
  opponent_chooses_unused_mode、ddd_conditional_grant、g_link_360＋
  name_addition、janken 系（partial 空）、s_class_invasion_hyperdimensional、
  choujigen_shoukan、revenge_chance_hyperdimensional、
  reversal_strike_hyperdimensional（超次元つき）。

設計（新規語彙＋最小エンジン修正）:
- 対象 dmex08-152「消王ケシカス」（pure 1）。公式文: 相手のクリーチャーが
  バトルゾーンに出て、その能力がトリガーする時、このクリーチャーを破壊して
  もよい。そうしたら、その能力はトリガーしない。
- 形は置換: replace {when: {event: trigger, subject: {owner: opp,
  filter: {types: [creature]}}}, optional: true, instead: [move self →
  graveyard, reason: destroy]}。EVENTS には "trigger" が第270弾から既に
  あり（自身の出た時能力が誘発したことの発表）、defs/schema の変更は不要。
- 誘発の否認は収集時に決めなければならない。誘発型能力として書くと
  h_resolve_pending はターン・プレイヤーの待機を先に解決するため、相手の
  ターン中の相手の誘発は否認より先に解決してしまう（実測の根拠: 905弾の
  strigger テストと同じ解決順）。そのため _collect_triggers が自身の出た時
  誘発を収集する地点（第270弾の trigger レコード発表と同じ条件）で、
  {event: trigger} の置換候補があれば誘発を保留し、新タスク deny_trigger
  へ諮問を委ねる。deny_trigger はターン→非ターンの順に choose_replacement
  を諮問する（_execute_replacement と同じ諮問順）。選ばれたら instead を
  解決して誘発は無かったことになり（2度トリガー・trigger レコード発表も
  無し）、断られたら誘発を待機列へ戻し、2度トリガーと発表も行う。
- 保留は once_per_turn / first_time の印を付ける前（否認された誘発が
  once を消費しないよう）。deny_trigger は断る時に印を付け直す（同じ能力が
  この束で二重に保留された場合の再確認つき）。
- 範囲の狭さ: 否認の対象は「出たクリーチャー自身の出た時能力」だけ。
  他カードの「クリーチャーが出た時」観測誘発は、発生源が出たカード自身で
  はないため諮問されない（T1983 で実測）。
- 範囲外として記録: op_cast_face 経由の呪文面の唱えは h_play の execute
  ゲートを通らないため execute 置換では無視できない（第902・905・906弾と
  同じ限定。trigger 否認とは別経路）。

テスト設計の罠:
- 置換キーは 'replace:T1981:0'（ケシカスにキーワード展開が無いため raw の
  0番のまま。第905弾の blocker ずれとは異なる）。
- p1 のターンで出すため、ドライバは p0 のターンを pass して p1 の main へ
  進む。ターン2のドローで p1 は T001 を1枚引くため、否認時の手札は
  ["T001"]、解決時は ["T001", "T001"] になる。
- pay_mana は選択肢が1通りなら決定を出さない（core.py:1341）。

次の番号: パイロット908 / プロト T1984。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

TEXT_907 = ("相手のクリーチャーがバトルゾーンに出て、その能力がトリガーする時、「ノーン!!」と叫びながら"
            "このクリーチャーを破壊してもよい。そうしたら、その能力はトリガーしない。"
            "（例えば、「このクリーチャーがバトルゾーンに出た時」で始まる能力はトリガーしない）")

REPLACE_907 = {
    "kind": "replace",
    "when": {"event": "trigger",
             "subject": {"owner": "opp", "filter": {"types": ["creature"]}}},
    "optional": True,
    "instead": [{"op": "move", "select": {"ref": "self"},
                 "to": "graveyard", "reason": "destroy"}],
}

FORM_1981 = {
    "id": "T1981", "name": "試験・ケシカス型",
    "types": ["creature"], "civs": ["zero"], "cost": 5, "mana": 1,
    "power": 5000, "races": ["ジョーカーズ"], "text": TEXT_907,
    "abilities": [copy.deepcopy(REPLACE_907)],
}

FORM_1982 = {
    "id": "T1982", "name": "試験・出た時ドロー型",
    "types": ["creature"], "civs": ["fire"], "cost": 2, "mana": 1,
    "power": 2000, "races": ["テスト"],
    "text": "このクリーチャーがバトルゾーンに出た時、カードを1枚引く。",
    "abilities": [{"kind": "trigger",
                   "when": {"event": "move", "to": "bz", "subject": "self"},
                   "effect": [{"op": "draw", "count": 1}]}],
}

FORM_1983 = {
    "id": "T1983", "name": "試験・出場観測ドロー型",
    "types": ["creature"], "civs": ["water"], "cost": 2, "mana": 1,
    "power": 2000, "races": ["テスト"],
    "text": "クリーチャーがバトルゾーンに出た時、カードを1枚引く。",
    "abilities": [{"kind": "trigger",
                   "when": {"event": "move", "to": "bz",
                            "subject": {"filter": {"types": ["creature"]}}},
                   "effect": [{"op": "draw", "count": 1}]}],
}

FORMS = {"T1981": FORM_1981, "T1982": FORM_1982, "T1983": FORM_1983}


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _play_opp(e, pid, replace=None, limit=800):
    """p1 が pid を main で実行する（p0 のターンを pass して p1 の main へ）。
    replace は choose_replacement で選ぶキー（'replace:T1981:0' /
    'decline'。None なら出た時点で失敗）。ターンが進んだら (None,
    seen_kinds) を返す（第905弾の _play と同じ止め方。解決後の main /
    attack は pass だけになり決定として出ないため、同じターン内の決定
    では止められない）。"""
    seen = []
    played = False
    p1_turn = None
    for _ in range(limit):
        if played and e.s.turn != p1_turn:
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
        if d["kind"] == "main" and d["player"] == 1 \
                and f"play:{pid}" in keys and not played:
            played = True
            p1_turn = e.s.turn
            e.answer([keys.index(f"play:{pid}")])
            continue
        if d["kind"] == "pay_mana":
            e.answer([0])
            continue
        if d["kind"] == "choose_replacement":
            assert replace is not None, \
                f"unexpected choose_replacement: {keys}"
            e.answer([keys.index(replace)])
            continue
        if played and d["kind"] in ("main", "attack") \
                and e.s.turn == p1_turn:
            return d, seen
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("play did not settle")


def _play(e, pid, replace=None, player=0, limit=500):
    """player が pid を main で実行する（第892弾の _play と同形）。
    replace は choose_replacement で選ぶキー。実行が終わり次の
    main/attack 決定が出たら (d, seen_kinds) を返す。"""
    seen = []
    played = False
    start_turn = e.s.turn
    for _ in range(limit):
        if played and e.s.turn != start_turn:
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
        if d["kind"] == "main" and d["player"] == player \
                and f"play:{pid}" in keys and not played:
            played = True
            e.answer([keys.index(f"play:{pid}")])
            continue
        if d["kind"] == "pay_mana":
            e.answer([0])
            continue
        if d["kind"] == "choose_replacement":
            assert replace is not None, \
                f"unexpected choose_replacement: {keys}"
            e.answer([keys.index(replace)])
            continue
        if d["kind"] in ("main", "attack") and e.s.turn == start_turn:
            # 同じターン内の main/attack でのみ止める。
            return d, seen
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("play did not settle")


# ---------- 形 ----------

def test_pilot907_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot907_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot907_form_matches_json_schema():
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


# ---------- 実挙動 ----------

def test_pilot907_trigger_denied(rules):
    """相手の出た時誘発は否認される（ケシカスを破壊し、ドロー無し。
    出たクリーチャー自体は場に残る）。"""
    e = setup(rules, {"bz": ["T1981"]},
              {"hand": ["T1982"], "mana": ["T1982", "T1982"]}, seed=907)
    _, seen = _play_opp(e, "T1982", replace="replace:T1981:0")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "bz", 0) == []
    assert _zone_defns(e, "graveyard", 0) == ["T1981"]
    assert _zone_defns(e, "bz", 1) == ["T1982"]
    assert _zone_defns(e, "hand", 1) == ["T001"]


def test_pilot907_trigger_declined(rules):
    """置換を断れば出た時誘発は通常どおり解決する（ドロー1枚）。
    ケシカスは場に残る。"""
    e = setup(rules, {"bz": ["T1981"]},
              {"hand": ["T1982"], "mana": ["T1982", "T1982"]}, seed=907)
    _, seen = _play_opp(e, "T1982", replace="decline")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "bz", 0) == ["T1981"]
    assert _zone_defns(e, "bz", 1) == ["T1982"]
    assert _zone_defns(e, "hand", 1) == ["T001", "T001"]


def test_pilot907_own_creature_not_denied(rules):
    """自分のクリーチャーの出た時誘発は否認されない（諮問自体が出ない）。"""
    e = setup(rules, {"bz": ["T1981"], "hand": ["T1982"],
                      "mana": ["T1982", "T1982"]}, seed=907)
    _, seen = _play(e, "T1982", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "bz", 0) == ["T1981", "T1982"]
    assert _zone_defns(e, "hand", 0) == ["T001"]


def test_pilot907_vanilla_not_denied(rules):
    """誘発を持たない相手クリーチャーの召喚は否認されない（諮問自体が
    出ない）。出たクリーチャーは場に残る。"""
    e = setup(rules, {"bz": ["T1981"]},
              {"hand": ["T1905"], "mana": ["T1905"]}, seed=907)
    _, seen = _play_opp(e, "T1905", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "bz", 1) == ["T1905"]
    assert _zone_defns(e, "bz", 0) == ["T1981"]


def test_pilot907_observe_trigger_not_denied(rules):
    """他カードの「クリーチャーが出た時」観測誘発は否認されない。
    T1983 の観測誘発が解決してドローする（諮問自体が出ない）。"""
    e = setup(rules, {"bz": ["T1981"]},
              {"bz": ["T1983"], "hand": ["T1905"], "mana": ["T1905"]},
              seed=907)
    _, seen = _play_opp(e, "T1905", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "bz", 1) == ["T1905", "T1983"]
    assert _zone_defns(e, "hand", 1) == ["T001", "T001"]
    assert _zone_defns(e, "bz", 0) == ["T1981"]
