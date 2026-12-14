# -*- coding: utf-8 -*-
"""語彙パイロット第905弾: effect_negation（呪文の効果の無視）— ドリフト、新規語彙なし。

対象 promoy20-073「王来文具ケシキング」（pure 1、gap effect_negation）。
partial は無視条項以外が銀行済み（power 5000、races ジョーカーズ／
ジョーカース、keywords [blocker]）。第2条項「相手のターン中、相手の
呪文の効果が実行される時、このクリーチャーを山札の下に置いてもよい。
そうしたら、その呪文の効果を無視する。」は第892弾の execute 置換と
既存の cond 原子 is_turn の合成で書ける。第3条項「自分のクリーチャー
の持つ、相手プレイヤーを攻撃できない能力をすべて無視する。」は第765弾
の mod ignore_cannot_attack: "player"（既存）で書ける。

選定（rejects 616件を再センサス。統合作業ブランチ、HEAD f918b76d 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113、aura 109、
dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game
23、duelist_link 20、outside_game 12、pandora_shift 4、
reversal_strike_hyperdimensional 3、dragheart_equip 2、
hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
dragheart_from_hyperspatial 1、aura_filter 1、outside_game_pack 1、
outside_game_music 1）。victory_icon_filter は消滅済み。climax_dorongo
1行（promoy12-090）は登録済み dmr12-028 の alias として解消済みの
stale 行（本弾で実測確認。ラウンド側で除去する）。
却下継続: copy_abilities (2、非均一）、master_j_tornado (2、GR含むため
範囲外）、king_cell (2、新タイプ＋合体）、venue_reference (2、partial
null・text 空）、ignore_spell_effects＋infinite_cost_power (2、多重・
partial null）、ore_evolution (1、物理ギミック）、look_replacement (1、
見るイベント無し）、multicolor_mana_buso (1、ドラグハート含む）、
soul_evolution (1、別機構）、trigger_negation (1、dmex08-152「消王
ケシカス」。「その能力はトリガーしない」は誘発の収集時諮問の新設が要る
設計判断のため見送り）、enters_replacement (1、超次元）、wd_field (1、
反転機構）、double_power (1、第2条項が他カードのテキスト改変）、
battle_power_external_count (1、実在の登録者数）、janken_text_filter (1、
ガチンコ・ジャッジのみ）、extra_turn_restriction (1、公式データに ???
を含むため正確に表せない）、super_s_back (1、ドラグハート条項を含むため
範囲外）、forbidden (1、禁断機構そのもの）、puzzle (1、現実のパズル要素
で表せない）、spell_counter (1、dmex19-m37。partial null。「相手が呪文
を唱えた時、その呪文とコストが同じジョーカーズ・カードを捨ててもよい。
そうしたら、その呪文は効果を失う」は唱えた時の誘発＋コスト一致条件の
検証が要るため本弾の対象外。後続候補として残す）、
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
discard 自体が未実装の前提債務あり）、oni_time (1、dmex10-024。鬼タイム
条件の上書き旗。鬼タイム機構そのものが未実装のため見送り）、
final_revolution_game_used (1、dm26rp2-dm001。ゲーム中の使用記録＋
「ゲームに負けない」＋離れない防止の複合で重いため見送り）。
候補として残す：oni_time (1、dmex10-024）、final_revolution_game_used
(1、dm26rp2-dm001）、cancel_spell_effect_on_cast (1、dm19-s03「超神星
マーキュリー・ギガブリザード」。メテオバーンは同じ execute 置換形で書ける
見込みだが、進化GV（evolve_from のリスト3体形）と下のカード選択
（under_of＋exists 条件）の検証が要るため本弾の対象外。後続候補として残す）、
spell_counter (1、dmex19-m37）。

設計（ドリフト）:
- 置換能力 replace {when: {event: execute, player: opp, subject:
  {filter: {types: [spell]}}}, if: {is_turn: opp}, optional: true,
  instead: [move {ref: self} → deck bottom, move {ref: event.subject}
  → graveyard]}（第892弾の execute 置換形。move には reason: put が必須。
  subject フィルタは types: [spell] で、クリーチャー召喚・タマシード
  実行は置換されない。is_turn: opp は _execute_replacement の if 評価で
  見る。S・トリガー等で相手が自分のターン中に唱えた呪文は置換されない）。
- 無視条項 static {affects: {zone: bz, owner: you, filter: {types:
  [creature]}}, mod: {ignore_cannot_attack: "player"}}（第765弾。
  cannot_attack_player キーワードは deny: [attack_player] の常在型）。
- defs/schema/エンジン/Rust の変更なし。新規 state フィールドなし。
- 範囲外として記録：op_cast_face（スマッシュ・バースト／ラスト・バースト）
  経由の呪文面の唱えは h_play の execute ゲートを通らないため、この置換
  では無視できない（第902弾の cast_via_named と同じ限定）。

proto T1974（promoy20-073 形）/T1976（攻撃不可クリーチャー型）。
T003（知識の泉・ドロー2）・T006（テスト・トルネード・S・トリガー呪文）・
T1904（素のタマシード）・T1905（素のクリーチャー）は既存プロトを再利用。
テスト設計の罠：choose_replacement のキー添字は読み込み後の能力一覧での
位置で、blocker キーワードの展開能力（0番）の分だけずれるため、置換は
'replace:T1974:1'（raw の 0番ではない）。
次の番号: パイロット906 / プロト T1977。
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

TEXT_905 = ("ブロッカー（このクリーチャーをタップして、相手クリーチャーの攻撃先をこのクリーチャーに変更してもよい）\n"
            "相手のターン中、相手の呪文の効果が実行される時、「ノーン!!」と叫びながらこのクリーチャーを山札の下に置いてもよい。そうしたら、その呪文の効果を無視する。\n"
            "自分のクリーチャーの持つ、相手プレイヤーを攻撃できない能力をすべて無視する。")

REPLACE_905 = {
    "kind": "replace",
    "when": {"event": "execute", "player": "opp",
             "subject": {"filter": {"types": ["spell"]}}},
    "if": {"is_turn": "opp"}, "optional": True,
    "instead": [{"op": "move", "select": {"ref": "self"}, "to": "deck",
                 "position": "bottom", "reason": "put"},
                {"op": "move", "select": {"ref": "event.subject"},
                 "to": "graveyard", "reason": "put"}],
}

STATIC_905 = {
    "kind": "static",
    "affects": {"zone": "bz", "owner": "you",
                "filter": {"types": ["creature"]}},
    "mod": {"ignore_cannot_attack": "player"},
}

FORM_1974 = {
    "id": "T1974", "name": "試験・ケシキング型",
    "types": ["creature"], "civs": ["light"], "cost": 5, "mana": 1,
    "power": 5000, "races": ["ジョーカーズ", "ジョーカース"],
    "keywords": ["blocker"], "text": TEXT_905,
    "abilities": [copy.deepcopy(REPLACE_905), copy.deepcopy(STATIC_905)],
}

FORM_1976 = {
    "id": "T1976", "name": "試験・攻撃不可型",
    "types": ["creature"], "civs": ["fire"], "cost": 1, "mana": 1,
    "power": 1000, "races": ["テスト"],
    "keywords": ["cannot_attack_player"],
    "text": "このクリーチャーは相手プレイヤーを攻撃できない。（第905弾）",
}

FORMS = {"T1974": FORM_1974, "T1976": FORM_1976}


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped(e, zone, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist(zone, p)
            if e.s.cards[c].defn == defn]


def _cid(e, defn, player=0):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def _play(e, pid, replace=None, player=0, limit=500):
    """player が pid を main で実行する（第892弾の _play と同形）。
    replace は choose_replacement で選ぶキー（'replace:T1974:1' /
    'decline'。None なら出た時点で失敗）。置換キーの添字は読み込み後の
    能力一覧での位置で、blocker キーワードの展開分（0番）だけずれる
    ため raw の 0番ではなく 1番になる。実行が終わり次の main/attack
    決定が出たら (d, seen_kinds) を返す。"""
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

def test_pilot905_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot905_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot905_form_matches_json_schema():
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

def test_pilot905_spell_negated(rules):
    """相手のターン中に相手が唱えた呪文は置換される（呪文は墓地へ、解決
    しない＝ドロー無し。ケシキングは山札の下へ。支払ったマナはタップ
    されたまま）。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1974"]}, seed=905)
    _, seen = _play(e, "T003", replace="replace:T1974:1")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "mana", 0) == ["T003", "T003"]
    assert sorted(_tapped(e, "mana", 0, "T003")) == [True, True]
    assert _zone_defns(e, "bz", 1) == []
    # 山札の下に置かれた（ドライバは p1 のターン2に入ってから止まるため
    # p1 は1枚引いており、山札枚数は数えない。下端だけ確かめる）。
    assert e.s.cards[e.s.zones["deck"][1][-1]].defn == "T1974"
    assert "T1974" in _zone_defns(e, "deck", 1)


def test_pilot905_spell_declined(rules):
    """置換を断れば呪文は通常どおり解決する（ドロー2枚、墓地へ）。
    ケシキングは場に残る。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1974"]}, seed=905)
    _, seen = _play(e, "T003", replace="decline")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "mana", 0) == ["T003", "T003"]
    assert _zone_defns(e, "bz", 1) == ["T1974"]


def test_pilot905_creature_not_negated(rules):
    """相手クリーチャーの召喚は置換されない（置換の諮問自体が出ない）。"""
    e = setup(rules, {"hand": ["T1905"], "mana": ["T1905"]},
              {"bz": ["T1974"]}, seed=905)
    _, seen = _play(e, "T1905", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "bz", 0) == ["T1905"]
    assert _zone_defns(e, "mana", 0) == ["T1905"]
    assert _zone_defns(e, "bz", 1) == ["T1974"]


def test_pilot905_tamaseed_not_negated(rules):
    """相手タマシードの実行は置換されない（subject が spell ではない）。"""
    e = setup(rules, {"hand": ["T1904"], "mana": ["T1904"]},
              {"bz": ["T1974"]}, seed=905)
    _, seen = _play(e, "T1904", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "bz", 0) == ["T1904"]
    assert _zone_defns(e, "mana", 0) == ["T1904"]
    assert _zone_defns(e, "bz", 1) == ["T1974"]


def test_pilot905_own_spell_not_negated(rules):
    """自分の呪文は置換されない（player: opp が当たらない）。"""
    e = setup(rules, {"bz": ["T1974"], "hand": ["T003"],
                      "mana": ["T003", "T003"]},
              {}, seed=905)
    _, seen = _play(e, "T003", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "bz", 0) == ["T1974"]


def test_pilot905_strigger_on_own_turn_not_negated(rules):
    """相手のターン中でない時に相手が唱えた呪文は置換されない。
    p1 のターン中に p0 が S・トリガーで T006 を唱える（executor は
    opp だが is_turn: opp が当たらない）。T006 は解決し、p1 の T001
    を破壊する。"""
    e = setup(rules, {"shield": ["T006"]},
              {"bz": ["T1974", "T001"]}, seed=905)
    seen = []
    attacked = False
    declared = False
    start_turn = e.s.turn
    for _ in range(800):
        d = e.advance()
        if d is None:
            break
        seen.append(d["kind"])
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 1 \
                and "attack:T001:player" in keys and not attacked:
            attacked = True
            e.answer([keys.index("attack:T001:player")])
            continue
        if d["kind"] == "declare_strigger" and d["player"] == 0 \
                and "strigger:T006" in keys and not declared:
            declared = True
            e.answer([keys.index("strigger:T006")])
            continue
        if d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
            continue
        if d["kind"] == "choose_replacement":
            # 出てはならない。decline して進め、最後に assert する。
            e.answer([keys.index("decline")])
            continue
        if declared and (e.s.turn != start_turn + 1
                         or (d["kind"] in ("attack", "main")
                             and d["player"] == 1)):
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    assert attacked and declared
    assert "choose_replacement" not in seen
    # T006 が解決して T001 を破壊。ケシキングは場に残る。
    assert _zone_defns(e, "graveyard", 1) == ["T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T006"]
    assert _zone_defns(e, "bz", 1) == ["T1974"]


def test_pilot905_ignore_cannot_attack_player(rules):
    """無視条項：ケシキングがいる時、攻撃不可クリーチャーは相手
    プレイヤーを攻撃できる（permits＋攻撃選択肢）。"""
    e = setup(rules, {"bz": ["T1974", "T1976"]}, seed=905)
    b = _cid(e, "T1976")
    assert e.permits(b, "attack_player")
    for _ in range(300):
        d = e.advance()
        assert d is not None
        if d["kind"] == "attack" and d["player"] == 0:
            keys = [o["key"] for o in d["options"]]
            assert "attack:T1976:player" in keys
            return
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no attack decision")


def test_pilot905_ignore_control(rules):
    """対照：ケシキングがいなければ攻撃不可クリーチャーは相手
    プレイヤーを攻撃できない。"""
    e = setup(rules, {"bz": ["T1976"]}, seed=905)
    b = _cid(e, "T1976")
    assert not e.permits(b, "attack_player")
