# -*- coding: utf-8 -*-
"""語彙パイロット第899弾: keep_selection_destroy_rest（出た時、各プレイヤーが
自身のクリーチャーを１体選び、残りをマナへ）— ドリフト（新規語彙なし）。

対象 dm25rp4-025「デル・フィンの虹勲章」（pure 1、gap
keep_selection_destroy_rest）。第892弾で execute 条項（相手の非クリーチャー
実行への置換）は T1903 形で解けており、partial は本条項以外完成済み。

第896・898弾は「選んで残りを動かす新選択形」として候補に残したが、再測定で
覆る：確立形の合成で書ける。

- 「相手に選ばせる」: choose {zone: bz, owner: opp, chooser: opp, count: 1}
  ＋ as: keep（登録済み dm22rp2x-039「ゴブレット＝ブレゴ」の出た時効果と
  同形。相手が自身のカードを1枚選び、残りから1枚破壊する）。
- 「選ばなかった残りすべて」: move {count: all, exclude: {ref: keep}}
  （登録済み dm24bd6-035「サスペンス・ザイン」の水晶武装４と同形。
  exclude は selectors.py:1070 の「〜以外の」参照除外）。
- 「同時に」: op `together`（移動対象を先にすべて決め、1つのイベントの束で
  同時に動かす。400.7。登録済みカードに先例あり）。
- 「各プレイヤー」: you の choose と opp の choose（chooser: opp）を
  順に並べる。タマシードを出したのは you のターンなので you が先に選ぶ
  （同時選択のターン・プレイヤー優先と一致）。
- 「持ち主のマナゾーン」: move {to: mana} は _raw_move が controller を
  owner にするため、各カードは持ち主のマナへ行く（既存の挙動）。

defs/schema/エンジン/Rust の変更なし。新規 state フィールドなし。

選定（rejects 622件を再センサス。統合作業ブランチ、HEAD 7efa4d01 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 106(+7)、aura 109、
dragheart 45、hyperdimensional_summon 42、psychic_filter 27、out_of_game 23、
duelist_link 20、outside_game 12、pandora_shift 4、reversal_strike_
hyperdimensional 2(+1)、dragheart_equip 2、hyperdimensional_weapon 2、
gr_evolution 1、gr_zone 1、psychic_chance 1、dragheart_from_hyperspatial 1、
aura_filter 1、outside_game_pack 1、outside_game_music 1）。
victory_icon_filter / climax_dorongo は消滅済み。却下継続: copy_abilities
(2、非均一）、master_j_tornado (2、GR含むため範囲外）、king_cell (2、新
タイプ＋合体）、venue_reference (2、データ欠落）、ignore_spell_effects＋
infinite_cost_power (2、多重・partial null）、ore_evolution (1、物理
ギミック）、look_replacement (1、見るイベント無し）、multicolor_mana_buso
(1、ドラグハート含む）、soul_evolution (1、別機構）、trigger_negation (1)／
effect_negation (1)／cancel_spell_effect_on_cast (1、negate 系は非均一）、
shield_deck_swap (1、新 op）、enters_replacement (1、超次元）、wd_field (1、
反転機構）、cast_via_named (1、経路記録）、double_power (1、第2条項が他
カードのテキスト改変）、battle_power_external_count (1、実在の登録者数）、
janken_text_filter (1、ガチンコ・ジャッジのみ）、extra_turn_restriction
(1、公式データに??? を含むため正確に表せない）、super_s_back (1、ドラグ
ハート条項を含むため範囲外）、forbidden (1、禁断機構そのもの）、puzzle
(1、現実のパズル要素で表せない）、climax_dorongo (1、ゴッド・リンク外し＋
出場制限の複合）、win_replacement_grandchild (1、現実の孫関係で表せない）、
spell_counter (1、呪文効果の無効化は negate 系で重い）、oni_time (1、鬼
タイム条件の上書き旗）、next_kirifudash_cost_reduction (1、次回キリフダッシュ
軽減の単発機構）、evolve_as_any_civ_race (1、進化照合の「任意として扱う」
付与）、discard_replacement_summon (1、op discard 自体が未実装の前提債務
あり）、grant_hyper_energy (1、唱える時の付与は支払い経路の諮問が要る）、
jigoku_henrei (1、能力使用時の誘発は能力使用イベントが要る）、wondouble
(1、両面呪文の同時使用は新しい唱え方）、ninja_k (1、跳次元召喚＝超次元
条項を含むため範囲外）、master_gods (1、GR召喚を含むため範囲外）、
final_revolution_game_used (1、ゲーム中の使用記録が要る）、
distinct_soul_count_condition (1、異なるソウルの数え＋op discard の前提
債務）、activate_when_can_attack (1、攻撃可否のイベントが無い）、
holy_field_grant_unspecified (1、「能力を持つ」が不特定）、
opponent_chooses_unused_mode (1、GR・サイキックの選択肢を含むため範囲外）、
ddd_conditional_grant (1、攻撃中クリーチャーのコスト参照の動的軽減）、
g_link_360＋name_addition (1、多重・ゴッド機構）、spell_resolve_to_deck_bottom
／infinite_cost／opponent_order_deck_bottom (1行3重）、
first_time_be_chosen_protection＋mana_treat_as_all_civs (1行多重）、
grant_mugen_climb＋saver_race_grant (1行多重）、ability_grant_to_hand＋
kirifuda_revo (1行多重）、opt_reduce_then_destroy_chosen_own_creature＋
cast_aura_from_graveyard (1行多重・aura 条項を含むため範囲外）、
janken 系 4行（streak／win_hand_event／loss_replace＋battle_outcome_replace／
text_filter。ジャンケン変種は別途）、face_down_shield＋
revolution_change_from_shield (1行多重）、s_back_filter (1、超次元条項と
多重）、sst_as_if_no_shield (1行、text/partial なし・データ欠落）、
seal_protection (1、超次元条項と多重）、battle_win_as_attacker (1、サイキック
条項と多重）、crossed_state／cross_free_permission (1行ずつ、超次元条項と
多重）、choujigen_shoukan／revenge_chance_hyperdimensional／
s_class_invasion_hyperdimensional (超次元）、real_world_weather_condition
(1、現実の天候で表せない）。
候補として残す：shield_deck_swap (1、dmex08-160。新 op が要る）、
cast_via_named (1、dmpcd02-b10。詠唱経路の記録が要る）、
next_kirifudash_cost_reduction (1、dmex19-m12）、evolve_as_any_civ_race
(1、dm25ex1-089）、oni_time (1、dmex10-024）、grant_hyper_energy
(1、dm24ex3-rp4s06）、final_revolution_game_used (1、dm26rp2-dm001）。

proto T1940（dm25rp4-025 形＝partial＋出た時誘発）。判別役：T001（自然・
コスト2）/T004（光・ブロッカー）/T005（火・スピードアタッカー）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。多色コスト6のためマナは
光・水・自然を各2枚（各文明1枚ずつ要る）。ターン1にドローはない。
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

ENTER_899 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "choose", "as": "keep_you",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "choose", "as": "keep_opp",
         "select": {"zone": "bz", "owner": "opp", "chooser": "opp",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "together", "body": [
            {"op": "move",
             "select": {"zone": "bz", "owner": "you",
                        "filter": {"types": ["creature"]},
                        "count": "all", "exclude": {"ref": "keep_you"}},
             "to": "mana", "reason": "put"},
            {"op": "move",
             "select": {"zone": "bz", "owner": "opp",
                        "filter": {"types": ["creature"]},
                        "count": "all", "exclude": {"ref": "keep_opp"}},
             "to": "mana", "reason": "put"},
        ]},
    ],
}

FORM_1940 = {
    "id": "T1940", "name": "試験・デル・フィンの虹勲章",
    "types": ["tamaseed"], "civs": ["light", "water", "nature"],
    "cost": 6, "mana": 1,
    "races": ["アポロニア・ドラゴン", "フュージョナー"],
    "keywords": ["shinka_rise", "unblockable"],
    "text": ("シンカライズ（このタマシードがクリーチャーであるかのように、この上に進化クリーチャーを置いてもよい）\n"
             "このタマシードが出た時、各プレイヤーは自身のクリーチャーを１体選び、残りの自身のクリーチャーをすべて持ち主のマナゾーンに置く。\n"
             "超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\n"
             "このクリーチャーはブロックされない。\n"
             "各ターンに１度、相手がクリーチャーではないカードを実行する時、このエレメントがタップしていれば、かわりにそのカードを持ち主のマナゾーンに置いてもよい。（第899弾）"),
    "abilities": [
        copy.deepcopy(ENTER_899),
        {"kind": "static", "choukon": True, "affects": "self",
         "mod": {"grant": ["unblockable"]}},
        {"kind": "replace", "optional": True, "once_per_turn": True,
         "if": {"tapped": True},
         "when": {"event": "execute", "player": "opp",
                  "subject": {"filter": {"not_types": ["creature"]}}},
         "instead": [{"op": "move", "select": {"ref": "event.subject"},
                      "to": "mana", "reason": "put"}]},
    ],
}

FORMS = {"T1940": FORM_1940}


# ---------- 駆動 ----------

class _Plan:
    """決定への回答計画。models: choose_cards で選ぶ defn 部分文字列の列。"""

    def __init__(self, models=None):
        self.models = list(models or [])
        self.seen = []


def _answer(e, plan, d):
    """決定 d に計画どおりに答える。"""
    plan.seen.append(d["kind"])
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "pay_mana":
        e.answer([0])
    elif k == "choose_cards":
        sub = plan.models.pop(0) if plan.models else None
        if sub:
            hit = [i for i, x in enumerate(keys) if sub in x]
            assert hit, f"no {sub} option in {keys}"
            e.answer([hit[0]])
        else:
            e.answer(list(range(d.get("min", 0))))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _play(e, plan, pid, player=0, limit=900):
    """player が pid を main で実行する。解決が終わり同じターンの
    main/attack 決定が出たら (d, seen) を返す。手札が空で main が自動 pass
    されてターンが進んだ場合も (None, seen) で止める（第892弾の作法）。"""
    played = False
    start_turn = e.s.turn
    for _ in range(limit):
        if played and e.s.turn != start_turn:
            return None, plan.seen
        d = e.advance()
        if d is None:
            return None, plan.seen
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
            continue
        if d["kind"] == "main" and d["player"] == player \
                and f"play:{pid}" in keys and not played:
            plan.seen.append("main")
            e.answer([keys.index(f"play:{pid}")])
            played = True
            continue
        _answer(e, plan, d)
        if played and d["kind"] in ("main", "attack") \
                and e.s.turn == start_turn:
            return d, plan.seen
    raise AssertionError("play did not settle")


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped(e, zone, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist(zone, p)
            if e.s.cards[c].defn == defn]


# ---------- 形 ----------

def test_pilot899_proto_form():
    assert {k: v for k, v in find(PROTO, "T1940").items()
            if k != "source"} == FORM_1940


def test_pilot899_parse():
    assert parse_card(copy.deepcopy(FORM_1940), TABLES) is not None


def test_pilot899_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1940)))
    assert not errs, [str(e)[:200] for e in errs]


# ---------- 実挙動 ----------

def test_pilot899_keep_one_rest_to_mana(rules):
    """各プレイヤーが1体残し、残りは持ち主のマナへ行く。
    you は T005 を残して T001 がマナへ、opp は T004 を残して T005 がマナへ。
    支払った6マナはタップされたまま。"""
    plan = _Plan(models=["T005", "T004"])
    e = setup(rules,
              {"hand": ["T1940"],
               "mana": ["T001", "T001", "T003", "T003", "T004", "T004"],
               "bz": ["T001", "T005"]},
              {"bz": ["T004", "T005"]}, seed=899)
    _, seen = _play(e, plan, "T1940")
    assert seen.count("choose_cards") == 2
    assert _zone_defns(e, "bz", 0) == ["T005", "T1940"]
    assert _zone_defns(e, "bz", 1) == ["T004"]
    assert _zone_defns(e, "mana", 0) == ["T001", "T001", "T001",
                                         "T003", "T003", "T004", "T004"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [False, True, True]
    assert sorted(_tapped(e, "mana", 0, "T003")) == [True, True]
    assert sorted(_tapped(e, "mana", 0, "T004")) == [True, True]
    assert _zone_defns(e, "mana", 1) == ["T005"]
    assert _tapped(e, "mana", 1, "T005") == [False]
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "graveyard", 0) == []


def test_pilot899_single_and_zero_creatures(rules):
    """you が1体だけ・opp が0体の場合。you はその1体を残し、opp の choose
    は候補無しで決定が出ない。何もマナへ動かない。
    なお you の choose は候補が1枚だけなので ask が決定を出さず自動回答
    される（core.py: 選択肢が一意なら決定を出さない）。"""
    plan = _Plan(models=[])
    e = setup(rules,
              {"hand": ["T1940"],
               "mana": ["T001", "T001", "T003", "T003", "T004", "T004"],
               "bz": ["T001"]},
              {"bz": []}, seed=899)
    _, seen = _play(e, plan, "T1940")
    assert seen.count("choose_cards") == 0
    assert _zone_defns(e, "bz", 0) == ["T001", "T1940"]
    assert _zone_defns(e, "bz", 1) == []
    assert _zone_defns(e, "mana", 0) == ["T001", "T001", "T003", "T003",
                                         "T004", "T004"]
    assert _zone_defns(e, "mana", 1) == []
    assert _zone_defns(e, "hand", 0) == []


def test_pilot899_keep_other_side(rules):
    """逆の残し方。you は T001 を残して T005 がマナへ、opp は T005 を残して
    T004 がマナへ。残す側が変わっても対称に動く。"""
    plan = _Plan(models=["T001", "T005"])
    e = setup(rules,
              {"hand": ["T1940"],
               "mana": ["T001", "T001", "T003", "T003", "T004", "T004"],
               "bz": ["T001", "T005"]},
              {"bz": ["T004", "T005"]}, seed=899)
    _, seen = _play(e, plan, "T1940")
    assert seen.count("choose_cards") == 2
    assert _zone_defns(e, "bz", 0) == ["T001", "T1940"]
    assert _zone_defns(e, "bz", 1) == ["T005"]
    assert _zone_defns(e, "mana", 0) == ["T001", "T001", "T003", "T003",
                                         "T004", "T004", "T005"]
    assert sorted(_tapped(e, "mana", 0, "T005")) == [False]
    assert _zone_defns(e, "mana", 1) == ["T004"]
    assert _tapped(e, "mana", 1, "T004") == [False]
