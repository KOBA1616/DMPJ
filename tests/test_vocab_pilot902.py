# -*- coding: utf-8 -*-
"""語彙パイロット第902弾: cond 原子 `cast_via_named`（特定カードの能力で唱えたかの照合）。

対象 dmpcd02-b10「魔弾ロマノフ・ストライク」(pure 1、gap cast_via_named)。
公式テキスト:「相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーの
パワーを－5000する。自分の《邪眼皇ロマノフI世》の能力を使って、この呪文を
墓地から唱えたら、このターン、相手の他のクリーチャーすべてのパワーを
－5000する。」

既存の受け口では書けない: 呪文の第2条項は「この呪文を特定カードの能力で
墓地から唱えた」ことを条件にする。cast イベントの `via` は出し方の種類
（kirifudash / s_trigger / d_d_d / rinne）しか持たず、どのカードの能力かは
記録されていない。`ddd_paid` / `alt_paid` / `vivid_paid` の cond 原子は
env の旗を読む先例だが、能力の主の特定までは届かない。

設計: (1) `op_play_free` が PlayTask に `via_card`（能力の主＝効果の発生源
カードの ref）を刻む。(2) h_play の呪文分岐で `env["cast_via"]` /
`env["cast_from"]`（唱えた元のゾーン）に載せる（`ddd_paid` の env 旗と
同じ作法）。(3) 新 cond 原子 `{cast_via_named: {name, from?}}` は印刷名
（cdef、add_names は見ない。能力の主は印刷名のカード）と、指定があれば
唱えた元のゾーンを照合する。`from` は省略可。schema.py の cond に追加し
card.schema.json を再生成。Rust は `_simple_cond` が未知の原子を False
にするため対象外（非 plain → Python へフォールバック）。新規 state
フィールドなし。

選定（rejects 619件を再センサス。統合作業ブランチ、HEAD 081ade04 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113、aura 109、
dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game
23、duelist_link 20、outside_game 12、pandora_shift 4、reversal_strike_
hyperdimensional 3、dragheart_equip 2、hyperdimensional_weapon 2、
gr_evolution 1、gr_zone 1、psychic_chance 1、dragheart_from_hyperspatial
1、aura_filter 1、outside_game_pack 1、outside_game_music 1）。多重ギャップ
行は18件。
却下継続: copy_abilities (2、非均一）、master_j_tornado (2、GR含むため
範囲外）、king_cell (2、新カードタイプ＋合体）、venue_reference (2、
partial null・text 空でデータ欠落）、ignore_spell_effects＋
infinite_cost_power (2行、多重・partial null）、ore_evolution (1、物理
ギミック）、look_replacement (1、見るイベント無し）、multicolor_mana_buso
(1、ドラグハート含む）、soul_evolution (1、別機構）、trigger_negation
(1)／effect_negation (1)／cancel_spell_effect_on_cast (1、negate 系は
非均一）、enters_replacement (1、超次元）、wd_field (1、反転機構）、
double_power (1、第2条項が他カードのテキスト改変）、
battle_power_external_count (1、実在の登録者数）、janken_text_filter
(1、ガチンコ・ジャッジのみ）、extra_turn_restriction (1、公式データに???
を含むため正確に表せない）、super_s_back (1、ドラグハート条項を含むため
範囲外）、forbidden (1、禁断機構そのもの）、puzzle (1、現実のパズル要素で
表せない）、climax_dorongo (1、ゴッド・リンク外し＋出場制限の複合）、
win_replacement_grandchild (1、現実の孫関係で表せない）、spell_counter
(1、呪文効果の無効化は negate 系で重い）、janken 系 (3、じゃんけんの現実
条件）、choujigen_shoukan (1、超次元）、master_gods (1、GR召喚3回で範囲
外）、ninja_k (1、超次元条項を含むため範囲外）、jigoku_henrei (1、地獄万雷
機構）、holy_field_grant_unspecified (1、付与対象が不明瞭）、
distinct_soul_count_condition (1、ソウル数の条件）、
opponent_chooses_unused_mode (1、相手が選ぶ未使用モード）、
activate_when_can_attack (1、攻撃可能時の起動）、sst_as_if_no_shield
(1、シールドが無いものとして扱う）、wondouble (1、W・ブレイカー系の別
機構）、real_world_weather_condition (1、現実の天気条件）、
revenge_chance_hyperdimensional (1、超次元）、s_class_invasion_
hyperdimensional (1、超次元）、ddd_conditional_grant (1、D・D・D 条件付き
付与）、discard_replacement_summon (1、op discard 自体が未実装の前提債務
あり）、battle_win_as_attacker (1、多重行・サイキック条項と併存）、
face_down_shield (1、多重行・革命チェンジと併存）、ability_grant_to_hand
(1、多重行・キリフダReVoと併存）、kirifuda_revo (1、多重行）、
s_back_filter (1、多重行・超次元条項と併存）、seal_protection (1、多重行・
超次元条項と併存）、opt_reduce_then_destroy_chosen_own_creature (1、他
条項と併存）、cast_aura_from_graveyard (1、オーラ条項のため範囲外）、
grant_mugen_climb＋saver_race_grant (1行、多重。墓地へのムゲンクライム
付与＋セイバー付与の複合）、revolution_change_from_shield＋
face_down_shield (1行、多重。S革命チェンジ＋表向きシールドの複合）。
oni_time (1、dmex10-024): 鬼タイム自体が未実装（converted/dmsim 内に
言及0件。rejects で鬼タイムに触れる行は当該1行のみ）のため、条件の上書き
旗だけでは書けず、鬼タイムのキーワード機構そのものの実装が先に要る。
見送り。
後続候補として残す：evolve_as_any_civ_race (dm25ex1-089）、oni_time
(dmex10-024、鬼タイム機構の実装が前提）、grant_hyper_energy
(dm24ex3-rp4s06）、final_revolution_game_used (dm26rp2-dm001）。

proto T1955（dmpcd02-b10 形＝choose＋modify -5000＋if cast_via_named）
/T1956（ロマノフI世役・墓地詠唱型、出場時誘発）/T1957（闇マナ役）
/T1958（相手クリーチャーA・選ぶ側）/T1959（相手クリーチャーB・他の側）
/T1960（ロマノフI世役・手札詠唱型、from 不一致の対照）/T1961（別名の
能力者、name 不一致の対照）。

注意: T1956/T1960/T1961 の誘発は出場時（move to bz）。実カード
dmpcd03-b03 の能力は攻撃時誘発だが、play_free→via_card の記録は誘発
種別に依らないため出場時誘発で駆動する（攻撃で駆動するとシールド・
ブレイク等の別経路が絡む）。攻撃時誘発の形自体は dmpcd03-b03 の登録形で
検証済み。conftest を import すると DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。ターン1にドローはない。
テスト駆動の罠: ask は選択肢が一意なら決定を出さない（core.py:1341）。
play_free の選択は候補1枚のため決定として現れず、models は呪文自身の
choose 分だけ用意すること。-5000 でパワー2000のクリーチャーは SBA で
破壊されるため、残存は bz/graveyard の所在で assert する。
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

COND = {"cast_via_named": {"name": "邪眼皇ロマノフI世", "from": "graveyard"}}

FORM_902_SPELL = [
    {"op": "choose",
     "select": {"zone": "bz", "owner": "opp", "filter": {"types": ["creature"]}, "count": 1},
     "as": "target"},
    {"op": "modify",
     "select": {"ref": "target"},
     "mod": {"power": -5000},
     "duration": "end_of_turn"},
    {"op": "if",
     "cond": COND,
     "then": [{"op": "modify",
               "select": {"zone": "bz", "owner": "opp", "filter": {"types": ["creature"]},
                          "count": "all", "exclude": {"ref": "target"}},
               "mod": {"power": -5000},
               "duration": "end_of_turn"}]},
]

MANA = ["T1957"] * 7
MANA5 = ["T1957"] * 5
OPP = ["T1958", "T1959"]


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
    elif k == "yes_no":
        e.answer([keys.index("yes")])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _play(e, plan, key, player=0, limit=900, plays=1):
    """main で key を plays 回選んで解決し、解決後の main/attack/charge で止める。
    解決後の決定には答えずにそのまま戻る（第901弾のドライバの罠）。"""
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


def _eng(rules, p0, p1=None, seed=902):
    p0 = dict(p0)
    p0.setdefault("deck", ["T1957"] * 10)   # 山札が0枚だと開始時のドローで deck_out してしまう
    spec = {"p0": p0, "p1": p1 or {}, "seed": seed, "deck_exact": [True, False]}
    return scenario.build(rules, spec, first_player=0)


def _defns(e, zone, p=0):
    # bz は共有ゾーンのため zlist だけでは相手と区別できない。所有者で絞る
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].owner == p)


def _cid(e, defn, zone, p=0):
    return next(c for c in e.zlist(zone, p)
                if e.s.cards[c].defn == defn and e.s.cards[c].owner == p)


# ---------- 形 ----------

def test_pilot902_proto_form():
    d = parse_card(find(PROTO, "T1955"), TABLES)
    assert d.spell == FORM_902_SPELL
    assert d.cost == 5 and d.civs == ["darkness"] and d.types == ["spell"]
    assert d.mana == 1 and d.races == ["ナイト"]


def test_pilot902_bad_cast_via_named_rejected():
    base = find(PROTO, "T1955")
    bad = copy.deepcopy(base)
    bad["spell"][2]["cond"] = {"cast_via_named": {"from": "graveyard"}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(base)
    bad["spell"][2]["cond"] = {"cast_via_named": {"name": "邪眼皇ロマノフI世", "from": "nowhere"}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(base)
    bad["spell"][2]["cond"] = {"cast_via_named": {"name": "邪眼皇ロマノフI世", "extra": 1}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(base)
    bad["spell"][2]["cond"] = {"cast_via_named": "邪眼皇ロマノフI世"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(base)
    bad["spell"][2]["cond"] = {"cast_via_named": {"name": ""}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot902_eval_cond_cast_via_named(rules):
    """cond 原子の直呼び: name＋from の両方を見る。"""
    e = _eng(rules, {"bz": ["T1956", "T1961"]})
    rom = _cid(e, "T1956", "bz")
    mage = _cid(e, "T1961", "bz")
    rgen = e.s.cards[rom].gen
    mgen = e.s.cards[mage].gen
    env = {"you": 0, "self": [rom, rgen], "vars": {}}
    assert e.eval_cond(COND, {**env, "cast_via": [rom, rgen], "cast_from": "graveyard"})
    assert not e.eval_cond(COND, {**env, "cast_via": [rom, rgen], "cast_from": "hand"})
    assert not e.eval_cond(COND, {**env, "cast_via": [mage, mgen], "cast_from": "graveyard"})
    assert not e.eval_cond(COND, env)
    # from 省略形は name だけで照合する
    assert e.eval_cond({"cast_via_named": {"name": "邪眼皇ロマノフI世"}},
                     {**env, "cast_via": [rom, rgen], "cast_from": "hand"})
    assert not e.eval_cond({"cast_via_named": {"name": "邪眼皇ロマノフI世"}}, env)


# ---------- 実挙動 ----------

def test_pilot902_via_romanoff_graveyard(rules):
    """ロマノフI世の能力で墓地から唱えた: 選んだ1体＋他の全員に -5000。
    両方ともパワー2000→-3000 で SBA 破壊される。"""
    e = _eng(rules, {"hand": ["T1956"], "mana": MANA, "graveyard": ["T1955"]},
             {"bz": OPP})
    plan = _Plan(models=["T1958"])
    _play(e, plan, "play:T1956")
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "graveyard", 1) == ["T1958", "T1959"]
    assert _defns(e, "graveyard", 0) == ["T1955"]
    assert _defns(e, "bz", 0) == ["T1956"]


def test_pilot902_normal_cast_from_hand(rules):
    """通常に手札から唱えた: 選んだ1体だけ -5000。もう1体は残る。"""
    e = _eng(rules, {"hand": ["T1955"], "mana": MANA5}, {"bz": OPP})
    plan = _Plan(models=["T1958"])
    _play(e, plan, "play:T1955")
    assert _defns(e, "bz", 1) == ["T1959"]
    assert _defns(e, "graveyard", 1) == ["T1958"]
    assert _defns(e, "graveyard", 0) == ["T1955"]


def test_pilot902_via_other_card(rules):
    """別名の能力で墓地から唱えた: name 不一致で選んだ1体だけ -5000。"""
    e = _eng(rules, {"hand": ["T1961"], "mana": MANA, "graveyard": ["T1955"]},
             {"bz": OPP})
    plan = _Plan(models=["T1958"])
    _play(e, plan, "play:T1961")
    assert _defns(e, "bz", 1) == ["T1959"]
    assert _defns(e, "graveyard", 1) == ["T1958"]
    assert _defns(e, "graveyard", 0) == ["T1955"]


def test_pilot902_via_romanoff_from_hand(rules):
    """ロマノフI世の能力で手札から唱えた: from 不一致で選んだ1体だけ -5000。"""
    e = _eng(rules, {"hand": ["T1960", "T1955"], "mana": MANA},
             {"bz": OPP})
    plan = _Plan(models=["T1958"])
    _play(e, plan, "play:T1960")
    assert _defns(e, "bz", 1) == ["T1959"]
    assert _defns(e, "graveyard", 1) == ["T1958"]
    assert _defns(e, "graveyard", 0) == ["T1955"]
