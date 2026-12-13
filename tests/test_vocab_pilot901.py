# -*- coding: utf-8 -*-
"""語彙パイロット第901弾: 新 op shield_deck_swap（シールドと山札の入れ替え）。

対象 dmex08-160「オールサンライズ」(pure 1、gap shield_deck_swap)。
公式テキスト:「自分のシールドゾーンにあるカードをすべてまとめてシャッフルし、
裏向きにして１つのシールドにする。その後、そのシールドの束と自分の山札を
入れ替える。（山札は１つのシールドになる）」

既存の受け口では書けない: シールドの束化（stack_on）＋山札との入れ替えを
1つの op で表す形が無く、move の合成だけでは「シールドを束にしてから
山札と入れ替える」という順序と束の扱いを表せない。

設計: 新 op `shield_deck_swap {player?}`（ops.py）。手順は
(1) シールドのトップを山札の下へ（束の下のカードは _apply_one が一緒に
動かす）。山札の先頭1枚をシールドへ。この順序なら山札を一度も空にしない
ため deck_emptied（104.2b）の誤記録を避けられる。(2) 残りの山札を move +
stack_on で束のトップへ重ねる（bind で新しい参照を取り直す。束のトップは
第1段階で動くため _apply_one 後の参照は stale になる）。(3) 山札を
シャッフルする（シャッフルされた旧シールドが山札になる）。
空のシールド／空の山札は無操作。move レコードの reason はすべて put。

発見層も追加: zone_graph._moves_of / bundle_canon._handle_op に
shield↔deck の移動を出す（swap と同形）。schema は OP_ARGS 由来で自動生成
（差分は新 op の34行のみ）。新規 state フィールドなし、Rust は従来どおり
stale。

選定（rejects 620件を再センサス。統合作業ブランチ、HEAD ccb2754d 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113（pure 106）、aura
109、dragheart 45、hyperdimensional_summon 43（pure 42）、psychic_filter
28（pure 27）、out_of_game 23、duelist_link 20、outside_game 12、
pandora_shift 4、reversal_strike_hyperdimensional 3、dragheart_equip 2、
hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
dragheart_from_hyperspatial 1、aura_filter 1、outside_game_pack 1、
outside_game_music 1）。多重ギャップ行は18件。
却下継続: copy_abilities (2、非均一）、master_j_tornado (2、GR含むため
範囲外）、king_cell (2、新カードタイプ＋合体）、venue_reference (2、partial
null・text 空でデータ欠落）、ignore_spell_effects＋infinite_cost_power
(2行、多重・partial null）、ore_evolution (1、物理ギミック）、
look_replacement (1、見るイベント無し）、multicolor_mana_buso (1、ドラグ
ハート含む）、soul_evolution (1、別機構）、trigger_negation (1)／
effect_negation (1)／cancel_spell_effect_on_cast (1、negate 系は非均一）、
enters_replacement (1、超次元）、wd_field (1、反転機構）、double_power
(1、第2条項が他カードのテキスト改変）、battle_power_external_count (1、
実在の登録者数）、janken_text_filter (1、ガチンコ・ジャッジのみ）、
extra_turn_restriction (1、公式データに??? を含むため正確に表せない）、
super_s_back (1、ドラグハート条項を含むため範囲外）、forbidden (1、禁断
機構そのもの）、puzzle (1、現実のパズル要素で表せない）、
win_replacement_grandchild (1、現実の孫関係で表せない）、spell_counter
(1、呪文効果の無効化は negate 系で重い）、climax_dorongo (1、ゴッド・
リンク外し＋出場制限の複合）、janken 系 (3、じゃんけんの現実条件）、
choujigen_shoukan (1、超次元）、master_gods (1、ゴッド・リンク）、
ninja_k (1、忍者・ストライク機構）、jigoku_henrei (1、地獄万雷機構）、
holy_field_grant_unspecified (1、付与対象が不明瞭）、
distinct_soul_count_condition (1、ソウル数の条件）、
opponent_chooses_unused_mode (1、相手が選ぶ未使用モード）、
activate_when_can_attack (1、攻撃可能時の起動）、sst_as_if_no_shield
(1、シールドが無いものとして扱う）、wondouble (1、W・ブレイカー系の
別機構）、real_world_weather_condition (1、現実の天気条件）、
revenge_chance_hyperdimensional (1、超次元）、
s_class_invasion_hyperdimensional (1、超次元）、ddd_conditional_grant
(1、D・D・D 条件付き付与）、discard_replacement_summon (1、op discard
自体が未実装の前提債務あり）。
後続候補として残す: cast_via_named (dmpcd02-b10、詠唱経路の記録が要る）、
evolve_as_any_civ_race (dm25ex1-089）、oni_time (dmex10-024）、
grant_hyper_energy (dm24ex3-rp4s06）、final_revolution_game_used
(dm26rp2-dm001）。

proto T1946（オールサンライズ形）/T1947（光マナ役）/T1948〜T1950
（シールド役）/T1951〜T1954（山札役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。ターン1にドローはない。
テスト駆動の罠: 解決後の main/attack/charge 決定に答えてから戻ると
main を pass して次ターンへ進んでしまう。_play は解決後の決定に答えず
そのまま戻る（2回唱えるテストは plays=2 で同じ main 内に収める）。
山札が空になる交換（シールド空）では、解決後の SBA で deck_out 敗北
してゲームが終わる（104.2b の既存解釈。シャッフル子タスクは走らない）。
山札空の分岐は実戦では到達しない（山札が空の時点でゲームが終わる）ため
op 直呼びの構造テストで確認する。
"""
import copy
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card # noqa: E402
from dmsim.base.workspace import load_rules # noqa: E402
from dmsim.engine import scenario # noqa: E402
from tests._conv_cache import PROTO, find # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

FORM_901 = [{"op": "shield_deck_swap"}]

MANA = ["T1947"] * 8
SHIELDS = ["T1948", "T1949", "T1950"]
DECK = ["T1951", "T1952", "T1953", "T1954"]


# ---------- 駆動 ----------

class _Plan:
    """決定への回答計画。models: choose_cards で選ぶ defn 部分文字列の列、
    mays: yes_no の回答列。"""

    def __init__(self, models=None, mays=None):
        self.models = list(models or [])
        self.mays = list(mays or [])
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
    elif k == "yes_no":
        ans = plan.mays.pop(0) if plan.mays else True
        e.answer([keys.index("yes" if ans else "no")])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _play(e, plan, key, player=0, limit=900, plays=1):
    """main で key を plays 回選んで解決し、最後の解決後の main/attack/charge
    で止める。解決後の決定には答えずにそのまま戻る（答えて pass すると
    main を過ぎて次ターンへ進んでしまう。第899弾のドライバの罠）。"""
    played = 0
    for _ in range(limit):
        d = e.advance()
        if d is None:
            raise AssertionError("game ended before settle")
        keys = [o["key"] for o in d["options"]]
        if played < plays and d["kind"] == "main" and d["player"] == player \
                and key in keys:
            plan.seen.append("main")
            e.answer([keys.index(key)])
            played += 1
            continue
        if played >= plays and d["kind"] in ("main", "attack", "charge"):
            return
        _answer(e, plan, d)
    raise AssertionError("settle not reached")


def _play_until_end(e, plan, key, player=0, limit=900):
    """main で key を選んで解決し、ゲームが終わるまで駆動する。
    （山札が空になる交換では、解決後の SBA で deck_out 敗北して終わる）"""
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None:
            assert played, "game ended before playing"
            return
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" and d["player"] == player \
                and key in keys:
            plan.seen.append("main")
            e.answer([keys.index(key)])
            played = True
            continue
        _answer(e, plan, d)
    raise AssertionError("game did not end")


def _rig(e, p, defns):
    """山札の上を指定した並びにする（シナリオはシャッフル済みなので直接並べ替える）。"""
    lst = e.s.zones["deck"][p]
    chosen = []
    for d in defns:
        chosen.append(next(c for c in lst if e.s.cards[c].defn == d and c not in chosen))
    lst[:] = chosen + [c for c in lst if c not in chosen]


def _defns(e, zone, p=0):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _bundle_defns(e, p=0):
    """シールドゾーンの束（トップ＋under）を defn の sorted 列で返す。"""
    tops = e.zlist("shield", p)
    assert len(tops) == 1, f"shield tops: {len(tops)}"
    top = tops[0]
    return sorted(e.s.cards[c].defn for c in [top] + list(e.s.cards[top].under))


def _in_graveyard(e, defn, p=0):
    return sum(1 for c in e.zlist("graveyard", p) if e.s.cards[c].defn == defn)


def _eng(rules, p0, seed=901):
    spec = {"p0": p0, "p1": {}, "seed": seed, "deck_exact": [True, False]}
    return scenario.build(rules, spec, first_player=0)


def _shuffle_notes(e, p=0):
    return [r for r in e.s.pub if r["kind"] == "shuffle"
            and r.get("zone") == "deck" and r.get("player") == p]


# ---------- 形 ----------

def test_pilot901_proto_form():
    d = parse_card(find(PROTO, "T1946"), TABLES)
    assert d.spell == FORM_901
    assert d.cost == 8 and d.civs == ["light"] and d.types == ["spell"]
    assert d.mana == 1


def test_pilot901_bad_shield_deck_swap_rejected():
    base = find(PROTO, "T1946")
    bad = copy.deepcopy(base)
    bad["spell"] = [{"op": "shield_deck_swap", "player": "nope"}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(base)
    bad2["spell"] = [{"op": "shield_deck_swap", "extra": 1}]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot901_moves_of_lists_shield_and_deck():
    from dmsim.engine.bundle_canon import moves_of
    ms = moves_of(FORM_901)
    assert {(m.src, m.dst) for m in ms} == {("shield", "deck"), ("deck", "shield")}


# ---------- 実挙動 ----------

def test_pilot901_swap_basic(rules):
    """シールド3枚・山札4枚: 山札＝旧シールド（シャッフル済み）、
    シールド＝旧山札1束。呪文は墓地へ。山札は一度も空にならない。"""
    e = _eng(rules, {"hand": ["T1946"], "mana": MANA,
                     "shield": SHIELDS, "deck": DECK})
    _rig(e, 0, DECK)
    plan = _Plan()
    _play(e, plan, "play:T1946")
    assert _in_graveyard(e, "T1946") == 1
    assert _defns(e, "deck") == SHIELDS
    assert _bundle_defns(e) == DECK
    assert len(_shuffle_notes(e)) == 1
    assert 0 not in e.s.deck_emptied


def test_pilot901_swap_empty_shield(rules):
    """シールド空・山札4枚: 山札は空になり、シールドは旧山札1束になる。
    山札が空になるため、解決後の SBA で deck_out 敗北してゲームが終わる
    （104.2b の既存解釈。山札が空の時点で敗北するのがこのエンジンの裁定で、
    本弾の範囲外）。シャッフル子タスクはゲーム終了で走らない。"""
    e = _eng(rules, {"hand": ["T1946"], "mana": MANA,
                     "shield": [], "deck": DECK})
    _rig(e, 0, DECK)
    plan = _Plan()
    _play_until_end(e, plan, "play:T1946")
    assert e.s.result == {"winner": 1, "reason": "deck_out", "turn": 1}
    # 呪文は唱えられたが、解決後の墓地移動の前にゲームが終わったため hold に残る。
    assert [e.s.cards[c].defn for c in e.s.hold] == ["T1946"]
    assert e.zlist("deck", 0) == []
    assert _bundle_defns(e) == DECK
    assert _shuffle_notes(e) == []


def test_pilot901_swap_empty_deck_op_level(rules):
    """山札空の分岐（op 直呼びでタスク構造を確認）。実戦では山札が空の時点で
    ゲームが終わる（104.2b の既存解釈。セットアップ時に山札が空だと最初の
    advance で deck_out 敗北する）ため、この分岐は通常の対局では到達しない
    防御的な枝。シールド→山札の記録だけが作られ、山札→シールドの記録も
    bind / move 子タスクも無く、シャッフル子タスクだけが付く。"""
    from dmsim.engine.ops import op_shield_deck_swap
    e = _eng(rules, {"hand": ["T1946"], "mana": MANA,
                     "shield": SHIELDS, "deck": DECK})
    shield_cids = list(e.s.zones["shield"][0])
    for c in list(e.s.zones["deck"][0]):
        e._raw_move(c, "graveyard")
    assert e.zlist("deck", 0) == []
    env = {"you": 0, "vars": {}}
    t = {"t": "effect", "ops": [{"op": "shield_deck_swap"}], "pc": 0,
         "env": env, "os": {}}
    before = len(e.s.tasks)
    op_shield_deck_swap(e, t, {"op": "shield_deck_swap"}, env)
    pushed = e.s.tasks[before:]
    assert len(pushed) == 2
    # _push は逆順に積むため、先頭がシャッフル子タスク、末尾が ev_task。
    assert pushed[0]["t"] == "effect"
    assert pushed[0]["ops"] == [{"op": "shuffle", "player": "you", "zone": "deck"}]
    assert pushed[-1]["t"] == "event"
    evs = pushed[-1]["evs"]
    assert len(evs) == 3
    assert sorted(ev["subject"][0] for ev in evs) == sorted(shield_cids)
    assert all(ev["to"] == "deck" and ev["reason"] == "put" for ev in evs)
    assert all(p["t"] != "bind" for p in pushed)


def test_pilot901_swap_twice_restores(rules):
    """2回唱える: 1回目で束のシールドができ、2回目で元に戻る。
    束のシールドを入力にしても正しく扱えることの確認。
    2回とも同じターン1の main で唱える（解決後の main に pass と答えると
    次ターンへ進み、ターン開始時のドローで山札のカードが手札へ逃げる）。"""
    e = _eng(rules, {"hand": ["T1946", "T1946"], "mana": ["T1947"] * 16,
                     "shield": SHIELDS, "deck": DECK})
    _rig(e, 0, DECK)
    _play(e, _Plan(), "play:T1946", plays=2)
    assert _in_graveyard(e, "T1946") == 2
    assert _defns(e, "deck") == DECK
    assert _bundle_defns(e) == SHIELDS
    assert len(_shuffle_notes(e)) == 2
    assert 0 not in e.s.deck_emptied
