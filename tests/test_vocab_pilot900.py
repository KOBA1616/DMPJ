# -*- coding: utf-8 -*-
"""語彙パイロット第900弾: cost_may の `via` 限定（次に使うキリフダッシュ
能力のコストを最大２少なくする）— 新規語彙（既存 mod の最小拡張）。

対象 dmex19-m12「勝熱龍主 モモキング」（pure 1、gap
next_kirifudash_cost_reduction、alias dmex13-km1）。第1条項（出た時、
山札上4枚を見てジョーカーズ1枚を手札へ、残りを好きな順序で山札の下へ）
は partial に完成済みで、第3条項（シールドをブレイクした時、このターン
中、自分が次に使う「キリフダッシュ」能力のコストを最大２少なくしても
よい。ただし、コストは１以下にはならない）だけが新語彙を要する。

選定（rejects 621件を再センサス。統合作業ブランチ、HEAD bc5145ba 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113、aura 109、
dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game
23、duelist_link 20、outside_game 12、pandora_shift 4、
reversal_strike_hyperdimensional 3、dragheart_equip 2、
hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
dragheart_from_hyperspatial 1、aura_filter 1、outside_game_pack 1、
outside_game_music 1、cast_aura_from_graveyard 1）。victory_icon_filter /
climax_dorongo は消滅済み。却下継続: copy_abilities (2、非均一）、
master_j_tornado (2、GR含むため範囲外）、king_cell (2、新タイプ＋合体）、
venue_reference (2、データ欠落）、ignore_spell_effects＋infinite_cost_power
(2、多重・partial null）、ore_evolution (1、物理ギミック）、
look_replacement (1、見るイベント無し）、multicolor_mana_buso (1、ドラグ
ハート含む）、soul_evolution (1、別機構）、trigger_negation (1)／
effect_negation (1)／cancel_spell_effect_on_cast (1、negate 系は非均一）、
shield_deck_swap (1、新 op）、enters_replacement (1、超次元）、wd_field
(1、反転機構）、cast_via_named (1、経路記録）、double_power (1、第2条項が
他カードのテキスト改変）、battle_power_external_count (1、実在の登録者数）、
janken_text_filter (1、ガチンコ・ジャッジのみ）、extra_turn_restriction
(1、公式データに??? を含むため正確に表せない）、super_s_back (1、ドラグ
ハート条項を含むため範囲外）、forbidden (1、禁断機構そのもの）、puzzle
(1、現実のパズル要素で表せない）、climax_dorongo (1、ゴッド・リンク外し＋
出場制限の複合）、win_replacement_grandchild (1、現実の孫関係で表せない）、
spell_counter (1、呪文効果の無効化は negate 系で重い）、
battle_win_as_attacker／face_down_shield／ability_grant_to_hand／
kirifuda_revo／s_back_filter／janken_streak_count／sst_as_if_no_shield／
janken_win_hand_event（行に text/partial なし、データ欠落）、
holy_field_grant_unspecified（「能力を持つ」が不特定）、
activate_when_can_attack (1、攻撃可否のイベントが無い）、
opponent_chooses_unused_mode (1、GR・サイキックの選択肢を含むため範囲外）、
ddd_conditional_grant (1、攻撃中クリーチャーのコスト参照の動的軽減）、
g_link_360＋name_addition (1、多重・ゴッド機構）、spell_resolve_to_deck_bottom
／infinite_cost／opponent_order_deck_bottom (1行3重）、
first_time_be_chosen_protection＋mana_treat_as_all_civs (1行多重）、
grant_mugen_climb＋saver_race_grant (1行多重）、
opt_reduce_then_destroy_chosen_own_creature＋cast_aura_from_graveyard
(1行多重・aura 条項を含むため範囲外）、janken 系 4行、face_down_shield＋
revolution_change_from_shield (1行多重）、seal_protection (1、超次元条項と
多重）、master_gods (1、GR召喚を含むため範囲外）、ninja_k (1、跳次元召喚＝
超次元条項を含むため範囲外）、choujigen_shoukan／
revenge_chance_hyperdimensional／s_class_invasion_hyperdimensional
(超次元）、real_world_weather_condition (1、現実の天候で表せない）、
jigoku_henrei (1、能力使用時の誘発は能力使用イベントが要る）、wondouble
(1、両面呪文の同時使用は新しい唱え方）、discard_replacement_summon (1、op
discard 自体が未実装の前提債務あり）、evolve_as_any_civ_race (1、進化照合の
「任意として扱う」付与）、oni_time (1、鬼タイム条件の上書き旗）、
grant_hyper_energy (1、唱える時の付与は支払い経路の諮問が要る）、
final_revolution_game_used (1、ゲーム中の使用記録が要る）。
候補として残す：shield_deck_swap (1、dmex08-160。新 op が要る）、
cast_via_named (1、dmpcd02-b10。詠唱経路の記録が要る）、
evolve_as_any_civ_race (1、dm25ex1-089）、oni_time (1、dmex10-024）、
grant_hyper_energy (1、dm24ex3-rp4s06）、final_revolution_game_used
(1、dm26rp2-dm001）。

設計：既存 mod `cost_may`（「次に使う〜のコストを最大N少なくする」の
確立形。dm29-046 の次呪文軽減、dm24bd3-013 の次アーマード軽減、dmex17-006
の次光カード軽減）に任意キー `via` を追加する。`via` 付きの cost_may は
その via での実行にだけ効き、`via` 無しは従来どおり印刷コストに効く。
キリフダッシュは op_play_self が PlayTask に cost_override（例：10）と
via: kirifudash を載せ、h_play の最終段は cost_override で総額を置き換える
（turn.py:2068-2069）ため、従来の cost_may では軽減できないことを実測で
確認した（印刷コストへの軽減を計算した直後に override で置き換える）。
変更は3箇所のみ：defs.py（cost_may 検証に `via` ∈ VIAS を追加）、
schema.py（cost_may の properties に `"via": {"enum": sorted(VIAS)}` を
追加し card.schema.json を再生成）、turn.py（_cost_may_avail に via 引数を
追加して `e.get("via") == via` で絞り込み、h_play の諮問で t.get("via") を
渡し、最終段で cost_override がある時は cost_may_total を override に
適用する）。_opt_reduced は via=None のまま呼ぶため通常召喚の見積もりは
変わらない。once の帳簿（turn_counters の `cost_may:{src}`）は従来どおり
で、modify で手札全体に付与しても発生源は1つ（core.py:1157 の src 付与）
のため「次に1回」が保たれる。新規 state フィールドなし、Rust は従来どおり
stale（Rust の cost_may は stub で、via 付きでも無視される）。

提出形 FORM_900 は partial の出た時誘発＋第3条項のブレイク誘発
（when {event: break, subject: self}。ブレイク記録の subject はブレイカー
そのもの。events.py:225-227）。軽減の付与先は手札のクリーチャー全体
（キリフダッシュ持ちだけに絞るフィルタは無いが、via 限定のため通常召喚に
は効かない）。alias の見込み: dmex13-km1（partial の source.aliases。
real／real_akashic／proto／converted に独自行なし。converted.yaml の
dmex19-m12 言及1件は他カードの注記のみ）。

proto T1941（dmex19-m12 形＝partial＋ブレイク誘発）/T1942（キリフダッシュ
獣・コスト10）/T1943（通常獣・対照）/T1944（キリフダッシュ小獣・コスト2・
下限1の試験）/T1945（キリフダッシュ獣２・once の試験）。判別役：T1090
（火・スピードアタッカー・単発ブレイカー。T005 は W・ブレイカーのため
ブレイク誘発が2回出て付与が重なるので使わない）。

テスト駆動の注意：ブレイク誘発の subject はブレイカー自身のため、攻撃する
のは T1941 自身（スピードアタッカー持ち）でなければならない。T1090 が
ブレイクしても T1941 の誘発は出ない。ターン1にドローはない。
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

TEXT_900 = ("スピードアタッカー\n"
            "このクリーチャーが出た時、自分の山札の上から４枚を見る。その中からジョーカーズを１枚相手に見せ、手札に加えてもよい。残りを好きな順序で山札の下に置く。\n"
            "このクリーチャーがシールドをブレイクした時、このターン中、自分が次に使う「キリフダッシュ」能力のコストを最大２少なくしてもよい。ただし、コストは１以下にはならない。")

ENTER_900 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 4,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "may", "body": [
            {"op": "choose",
             "select": {"ref": "pile",
                        "filter": {"races": ["ジョーカーズ"]}, "count": 1},
             "as": "pick"},
            {"op": "move", "select": {"ref": "pick"}, "to": "hand",
             "reason": "put"}]},
        {"op": "move", "select": {"ref": "pile", "count": "all"},
         "to": "deck", "reason": "put", "position": "bottom",
         "order": "choose"},
    ],
}

BREAK_900 = {
    "kind": "trigger",
    "when": {"event": "break", "subject": "self"},
    "effect": [
        {"op": "modify",
         "select": {"zone": "hand", "owner": "you",
                    "filter": {"types": ["creature"]}},
         "duration": "end_of_turn", "dynamic": True,
         "mod": {"cost_may": {"amount": 2, "min": 1, "once": True,
                              "via": "kirifudash"}}},
    ],
}

FORM_1941 = {
    "id": "T1941", "name": "試験・勝熱龍主 モモキング",
    "types": ["creature"], "civs": ["fire", "nature"],
    "cost": 4, "power": 5000,
    "races": ["ヒーロー・ドラゴン", "ジョーカーズ", "チーム切札"],
    "mana": 1, "keywords": ["speed_attacker"],
    "text": TEXT_900,
    "abilities": [copy.deepcopy(ENTER_900), copy.deepcopy(BREAK_900)],
}

KIRIFUDASH_ABILITY = {
    "kind": "trigger", "optional": True,
    "when": {"broke": True, "event": "attack_end",
             "subject": {"owner": "you"}},
    "zone": "hand",
    "effect": [{"op": "may", "body": [
        {"op": "play_self", "cost": 10, "civs": ["nature"],
         "via": "kirifudash"}]}],
}

FORM_1942 = {
    "id": "T1942", "name": "試験・キリフダッシュ獣",
    "types": ["creature"], "civs": ["nature"],
    "cost": 3, "power": 2000,
    "races": ["ジョーカーズ", "チーム切札"], "mana": 1,
    "text": ("キリフダッシュ [nn10]（自分のクリーチャーの攻撃の終わりに、"
             "そのクリーチャーがその攻撃中にシールドをブレイクしていれば、"
             "このクリーチャーを [nn10]支払って召喚してもよい）"),
    "abilities": [copy.deepcopy(KIRIFUDASH_ABILITY)],
}

FORM_1943 = {
    "id": "T1943", "name": "試験・通常獣",
    "types": ["creature"], "civs": ["nature"],
    "cost": 3, "power": 2000, "races": ["テスト"], "mana": 1,
    "text": "",
}

FORM_1944 = {
    "id": "T1944", "name": "試験・キリフダッシュ小獣",
    "types": ["creature"], "civs": ["nature"],
    "cost": 2, "power": 1000,
    "races": ["ジョーカーズ", "チーム切札"], "mana": 1,
    "text": ("キリフダッシュ [nn02]（自分のクリーチャーの攻撃の終わりに、"
             "そのクリーチャーがその攻撃中にシールドをブレイクしていれば、"
             "このクリーチャーを [nn02]支払って召喚してもよい）"),
    "abilities": [{
        "kind": "trigger", "optional": True,
        "when": {"broke": True, "event": "attack_end",
                 "subject": {"owner": "you"}},
        "zone": "hand",
        "effect": [{"op": "may", "body": [
            {"op": "play_self", "cost": 2, "civs": ["nature"],
             "via": "kirifudash"}]}],
    }],
}

FORM_1945 = {
    "id": "T1945", "name": "試験・キリフダッシュ獣２",
    "types": ["creature"], "civs": ["nature"],
    "cost": 3, "power": 2000,
    "races": ["ジョーカーズ", "チーム切札"], "mana": 1,
    "text": ("キリフダッシュ [nn10]（自分のクリーチャーの攻撃の終わりに、"
             "そのクリーチャーがその攻撃中にシールドをブレイクしていれば、"
             "このクリーチャーを [nn10]支払って召喚してもよい）"),
    "abilities": [copy.deepcopy(KIRIFUDASH_ABILITY)],
}

FORMS = {"T1941": FORM_1941, "T1942": FORM_1942, "T1943": FORM_1943,
         "T1944": FORM_1944, "T1945": FORM_1945}


# ---------- 駆動 ----------

def _drive(e, attackers, first_choose=None, max_steps=900):
    """attackers の順に攻撃する。キリフダッシュの確認に yes、cost_may は
    reduce、pay_mana は先頭で答える。first_choose が与えられれば最初の
    choose_cards 決定だけその index で答える（軽減を断る試験用）。攻撃が
    終わり同じターンの main/attack 決定か次の charge が出たら seen を返す。
    charge は各ターンの最初に来るため、攻撃前は pass で進める。
    注意: pay_mana は選択肢が1通りなら決定を出さない（core.py:1341）
    ため、支払いは seen ではなくタップ枚数で確かめる。"""
    seen = []
    pending = list(attackers)
    attacked = False
    n_choose = 0
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return seen
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and pending and pending[0] in keys:
            e.answer([keys.index(pending.pop(0))])
            attacked = True
            seen.append("attack")
            continue
        if kind in ("main", "attack") and not pending:
            return seen
        if kind == "charge":
            if attacked and not pending:
                return seen
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if "yes" in keys and "no" in keys:
            seen.append("yes_no")
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "pay_mana":
            seen.append("pay_mana")
            e.answer([0])
        elif kind == "choose_cards":
            seen.append("choose_cards")
            if first_choose is not None and n_choose == 0:
                e.answer([first_choose])
            else:
                e.answer([0])
            n_choose += 1
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
            seen.append(kind)
    raise AssertionError("drive did not settle")


def _zone_defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped(e, zone, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist(zone, p)
            if e.s.cards[c].defn == defn]


# ---------- 形 ----------

def test_pilot900_proto_form():
    for cid, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, cid).items()
                if k != "source"} == form, cid


def test_pilot900_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot900_form_matches_json_schema():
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


def test_pilot900_bad_via_forms():
    bad = copy.deepcopy(FORM_1941)
    bad["abilities"][1]["effect"][0]["mod"]["cost_may"]["via"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1941)
    bad["abilities"][1]["effect"][0]["mod"]["cost_may"]["via"] = 123
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot900_kirifudash_reduced(rules):
    """T1941 が攻撃してブレイクし、キリフダッシュ獣 T1942 が 10→8 で出る。
    マナ10枚のうち8枚タップ、2枚残る。cost_may の諮問は1回だけ。"""
    e = setup(rules,
              {"bz": ["T1941"], "hand": ["T1942"],
               "mana": ["T001"] * 10},
              {"bz": [], "deck": ["T001"] * 15}, seed=900)
    seen = _drive(e, ["attack:T1941:player"])
    assert seen.count("choose_cards") == 1
    # pay_mana は組み合わせが1通りなら決定を出さないため seen には出ない。
    # 支払いはタップ枚数で確かめる（10-2=8 枚タップ、2 枚残る）。
    assert _zone_defns(e, "bz", 0) == ["T1941", "T1942"]
    assert _zone_defns(e, "hand", 0) == []
    assert sorted(_tapped(e, "mana", 0, "T001")) == [False] * 2 + [True] * 8


def test_pilot900_min_floor(rules):
    """キリフダッシュ・コスト2の T1944 は 2-2=0 ではなく下限1で出る。
    マナ2枚のうち1枚タップ、1枚残る。"""
    e = setup(rules,
              {"bz": ["T1941"], "hand": ["T1944"],
               "mana": ["T001"] * 2},
              {"bz": [], "deck": ["T001"] * 15}, seed=900)
    seen = _drive(e, ["attack:T1941:player"])
    assert seen.count("choose_cards") == 1
    assert _zone_defns(e, "bz", 0) == ["T1941", "T1944"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [False, True]


def test_pilot900_normal_summon_not_reduced(rules):
    """付与があっても通常召喚は軽減されない。main は attack の前にしかない
    ため、同じターンに通常召喚を実行して確かめることはできない。そこで
    付与が有効な攻撃直後の状態で確かめる。T1090 を第2の攻撃者として置き、
    T1941 の攻撃後に攻撃決定が出たところで止める（ターン終了前に観測する。
    charge まで進めると end_of_turn の付与が切れて照会が空になる）。"""
    e = setup(rules,
              {"bz": ["T1941", "T1090"], "hand": ["T1943"],
               "mana": ["T001"] * 3},
              {"bz": [], "deck": ["T001"] * 15}, seed=900)
    seen = _drive(e, ["attack:T1941:player"])
    assert "attack" in seen
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T1943")
    assert e._cost_may_avail(cid, None) == []
    via = e._cost_may_avail(cid, None, via="kirifudash")
    assert len(via) == 1 and via[0]["amount"] == 2 \
        and via[0]["min"] == 1 and via[0]["once"] is True
    assert e._opt_reduced(cid, None, e.cdef(cid).face(None), None) is None
    assert sorted(_zone_defns(e, "bz", 0)) == ["T1090", "T1941"]
    assert _zone_defns(e, "hand", 0) == ["T1943"]


def test_pilot900_once(rules):
    """同じターンにキリフダッシュを2回使うと、2回目は軽減されない。
    T1942 が 8、T1945 が 10 で出て、マナ18枚がすべてタップされる。
    cost_may の諮問は最初の1回だけ。"""
    e = setup(rules,
              {"bz": ["T1941"], "hand": ["T1942", "T1945"],
               "mana": ["T001"] * 18},
              {"bz": [], "deck": ["T001"] * 15}, seed=900)
    seen = _drive(e, ["attack:T1941:player"])
    assert seen.count("choose_cards") == 1
    # pay_mana は組み合わせが1通りなら決定を出さないため seen には出ない。
    # 支払いはタップ枚数で確かめる（8+10=18 枚タップ）。
    assert _zone_defns(e, "bz", 0) == ["T1941", "T1942", "T1945"]
    assert _zone_defns(e, "hand", 0) == []
    assert sorted(_tapped(e, "mana", 0, "T001")) == [True] * 18


def test_pilot900_decline_keeps_reduction(rules):
    """軽減を断れば（normal を選べば）once 印は付かず、同じターンの
    次のキリフダッシュで使える。T1942 を断って全額10で出し、T1945 を
    8で出す。マナ18枚がすべてタップされる。"""
    e = setup(rules,
              {"bz": ["T1941"], "hand": ["T1942", "T1945"],
               "mana": ["T001"] * 18},
              {"bz": [], "deck": ["T001"] * 15}, seed=900)
    # 最初の cost_may 諮問だけ normal（index 1）を選んで軽減を断る。
    seen = _drive(e, ["attack:T1941:player"], first_choose=1)
    assert seen.count("choose_cards") == 2
    assert _zone_defns(e, "bz", 0) == ["T1941", "T1942", "T1945"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [True] * 18
