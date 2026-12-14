# -*- coding: utf-8 -*-
"""語彙パイロット第898弾: 面項目 spell_after（バズレンダで繰り返されない後区画）。

対象 dmex09-032「山札の裏側教えます」(pure 1、gap
bazurenda_spell_partial_repeat)。第26弾のバズレンダは呪文の spell 全体を
1+追加支払い回数だけ繰り返すが、この呪文は {OL} 能力だけが繰り返しの対象で、
「カードを１枚引く」は {OL} の外にあり1回だけ使う。既存の受け口では書けない:

- spell にドローを入れるとバズレンダで繰り返されてしまう（3回引く）。
- after_resolve に置くと、解決後の移動（墓地へ）の後でドローすることになり
厳密でない（実測: turn.py は移動タスクを after_resolve 子タスクより先に
積み、_push は引数順に実行する。converted の dmr14-046 の注記にある
「墓地移動前に実行される」は誤り。さらに raw 直読の after_resolve は
_load_face が読まず、キーワードの card 節からしか載らないため
dmr14-046 他3枚の after_resolve は dead data になっている。いずれも
本弾の範囲外の開き債務として記録する）。

設計: 面項目 `spell_after: [ops]` を新設する。呪文の解決中に、spell
（バズレンダで繰り返される区画）の後で1回だけ実行し、解決後の移動より
前に実行される。バズレンダの無い呪文でも spell の後で1回実行される。
op_cast_face（スマッシュ・バースト等）でも spell の後で1回実行する。
op_repeat_spell は従来どおり spell 列だけを再実行する（spell_after は
含めない。docstring の「spell 列」どおり）。

変更: defs.py（Face/CardDef の項目＋_load_face の raw 直読＋検証）、
schema.py（面項目）、dataaudit.py（BASIC_FIELDS）、turn.py（h_play の
呪文解決タスク列）、ops.py（op_cast_face）、bundle_canon.py・
zone_graph.py（AI 用の移動列挙に spell_after を追加。after_resolve と
同形）、rustcore.py（_is_plain_spell から spell_after 付きを除外）。
新規 state フィールドなし、Rust は従来どおり stale。

実測した既存の不具合も修復（本弾の対照テスト T1937 が前提にする
「バズレンダは spell 全体を 1+追加回数繰り返す」がそもそも動いて
いなかった）: turn.py の `tasks = [ev_task(cev),
*([_child(spell_ops, env)] * reps)]` は同一 dict の繰り返しで、
1回目の実行で pc が進んだ同じオブジェクトが2回目以降も積まれ、
即 pop されて実行されない（追加2回支払ってもドローは1回）。
子タスクを回ごとに生成し vars も回ごとに新しくする（op_repeat_spell
と同形）。第26弾の T078 はクリーチャーで、誘発の繰り返しは
events.py:2145 の別経路のため未検出だった。登録済みバズレンダ呪文
（dm23bd5-058 ほか）にも同じ影響があるはずで、別途の検証が要る。

選定（rejects 623件を再センサス。統合作業ブランチ、HEAD e7710c68 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113、aura 109、
dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game
23、duelist_link 20、outside_game 12、pandora_shift 4 ほか）。
victory_icon_filter / climax_dorongo は消滅済み。却下継続: copy_abilities
(2、非均一）、master_j_tornado (2、GR含むため範囲外）、king_cell (2、新
タイプ＋合体）、venue_reference (2、データ欠落）、ignore_spell_effects＋
infinite_cost_power (2、多重・partial null）、ore_evolution (1、物理
ギミック）、look_replacement (1、見るイベント無し）、multicolor_mana_buso
(1、ドラグハート含む）、soul_evolution (1、別機構）、trigger_negation (1)／
effect_negation (1)／cancel_spell_effect_on_cast (1、negate 系は非均一）、
shield_deck_swap (1、新 op）、enters_replacement (1、超次元）、wd_field
(1、反転機構）、cast_via_named (1、経路記録）、double_power (1、第2条項が
他カードのテキスト改変）、battle_power_external_count (1、実在の登録者数）、
janken_text_filter (1、ガチンコ・ジャッジのみ）、extra_turn_restriction
(1、公式データに??? を含むため正確に表せない）、super_s_back (1、ドラグ
ハート条項を含むため範囲外）、forbidden (1、禁断機構そのもの）、puzzle
(1、現実のパズル要素で表せない）、climax_dorongo (1、ゴッド・リンク外し＋
出場制限の複合）、grant_hyper_energy (1、唱える時の付与は支払い経路の諮問
が要るため本弾では見送り。候補として残す）、next_kirifudash_cost_reduction
(1、次回キリフダッシュ軽減の単発機構。候補として残す）、evolve_as_any_civ_race
(1、進化照合の「任意として扱う」付与。候補として残す）、oni_time (1、鬼タイム
条件の上書き旗。候補として残す）、discard_replacement_summon (1、op discard
自体が未実装の前提債務あり。候補として残す）。

proto T1936（バズレンダ後区画呪文＝dmex09-032 形）/T1937（バズレンダ全体
繰り返し呪文・対照）/T1938（後区画呪文・バズレンダ無し）/T1939（後区画
のみ呪文・spell 空）。判別役: T009（水マナ役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card # noqa: E402
from dmsim.base.workspace import load_rules # noqa: E402
from dmsim.engine import scenario # noqa: E402
from tests._conv_cache import PROTO, find # noqa: E402
from tests.conftest import setup # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

OL_898 = [
{"op": "choose",
"select": {"zone": "deck", "owner": "you", "from_top": 2,
"look": True, "count": "all"},
"as": "pile"},
{"op": "choose", "select": {"ref": "pile", "count": 1}, "as": "picked"},
{"op": "move", "select": {"ref": "picked"}, "to": "deck",
"reason": "put", "position": "bottom"},
]
AFTER_898 = [{"op": "draw", "count": 1}]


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
            if sub.startswith("@"):   # "@0" のように index を直接指定する（look 無しで
                e.answer([int(sub[1:])])   # 選択肢が 'deck' と隠れる pile 選び用）
            else:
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


def _play(e, plan, key, player=0, limit=900):
    """main で key を選んで解決し、解決後の main/attack/charge で止める。"""
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None:
            raise AssertionError("game ended before settle")
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" and d["player"] == player \
                and key in keys:
            plan.seen.append("main")
            e.answer([keys.index(key)])
            played = True
            continue
        _answer(e, plan, d)
        if played and d["kind"] in ("main", "attack", "charge"):
            return
    raise AssertionError("settle not reached")


def _rig(e, p, defns):
    """山札の上を指定した並びにする（シナリオはシャッフル済みなので直接並べ替える）。"""
    lst = e.s.zones["deck"][p]
    chosen = []
    for d in defns:
        chosen.append(next(c for c in lst if e.s.cards[c].defn == d and c not in chosen))
    lst[:] = chosen + [c for c in lst if c not in chosen]


def _deck_top(e, n, p=0):
    return [e.s.cards[c].defn for c in e.zlist("deck", p)[:n]]


def _hand_defns(e, p=0):
    return sorted(e.s.cards[c].defn for c in e.zlist("hand", p))


def _in_graveyard(e, defn, p=0):
    return any(e.s.cards[c].defn == defn for c in e.zlist("graveyard", p))


# ---------- 形 ----------

def test_pilot898_proto_form():
    d = parse_card(find(PROTO, "T1936"), TABLES)
    assert d.spell == OL_898
    assert d.spell_after == AFTER_898
    assert d.bazurenda == {"cost": 1, "civs": []}
    d37 = parse_card(find(PROTO, "T1937"), TABLES)
    assert d37.spell == AFTER_898
    assert d37.spell_after == []
    d38 = parse_card(find(PROTO, "T1938"), TABLES)
    assert d38.spell == AFTER_898
    assert d38.spell_after == AFTER_898
    d39 = parse_card(find(PROTO, "T1939"), TABLES)
    assert d39.spell == []
    assert d39.spell_after == AFTER_898


def test_pilot898_bad_spell_after_rejected():
    base = find(PROTO, "T1938")
    bad = copy.deepcopy(base)
    bad["spell_after"] = "draw"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(base)
    bad2["spell_after"] = [{"op": "no_such_op"}]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


# ---------- 実挙動 ----------

def test_pilot898_bazurenda_spell_after_runs_once_after_reps(rules):
    """T1936 に追加で2回支払う（{OL}は3回、ドローは1回）。山札の並びで
    順序まで確かめる: 上 [T001,T002,T004,T005,T007,T008] →
    各回は上の1枚を下へ → [T002..] → [T004..] → [T005..] → ドローで T005
    を引く。手札は T005 のみ、山札の上は [T007,T008,T001]。"""
    e = setup(rules, {"hand": ["T1936"], "mana": ["T009"] * 4,
                      "deck": ["T001", "T002", "T004", "T005", "T007", "T008"]},
              {}, seed=898)
    _rig(e, 0, ["T001", "T002", "T004", "T005", "T007", "T008"])
    # count: all の pile 選びは決定を出さない（候補順で全て取る）ため、
    # models は pile からの1枚選び（look 無しで 'deck' と隠れるので index 指定）分だけ。
    plan = _Plan(models=["@0", "@0", "@0"], mays=[True, True, False])
    _play(e, plan, "play:T1936")
    assert "yes_no" in plan.seen
    assert plan.mays == [] and plan.models == []
    assert _hand_defns(e) == ["T005"]
    assert _deck_top(e, 3) == ["T007", "T008", "T001"]
    assert _in_graveyard(e, "T1936")


def test_pilot898_bazurenda_no_extra_spell_after_runs_once(rules):
    """T1936 に追加支払いなし（{OL}は1回、ドローは1回）。上
    [T001,T002,...] → T001 を下へ → ドローで T002 を引く。"""
    e = setup(rules, {"hand": ["T1936"], "mana": ["T009"] * 2,
                      "deck": ["T001", "T002", "T004", "T005", "T007", "T008"]},
              {}, seed=898)
    _rig(e, 0, ["T001", "T002", "T004", "T005", "T007", "T008"])
    plan = _Plan(models=["@0"], mays=[False])
    _play(e, plan, "play:T1936")
    assert plan.mays == [] and plan.models == []
    assert _hand_defns(e) == ["T002"]
    assert _deck_top(e, 3) == ["T004", "T005", "T007"]
    assert _in_graveyard(e, "T1936")


def test_pilot898_bazurenda_without_spell_after_repeats_whole_spell(rules):
    """対照 T1937（spell_after 無し）に2回追加支払い: ドローが3回走る。"""
    e = setup(rules, {"hand": ["T1937"], "mana": ["T009"] * 4,
                      "deck": ["T001"] * 6},
              {}, seed=898)
    plan = _Plan(mays=[True, True, False])
    _play(e, plan, "play:T1937")
    assert plan.mays == []
    assert _hand_defns(e) == ["T001", "T001", "T001"]
    assert _in_graveyard(e, "T1937")


def test_pilot898_spell_after_without_bazurenda(rules):
    """対照 T1938（バズレンダ無し）: spell で1枚、spell_after で1枚引く。"""
    e = setup(rules, {"hand": ["T1938"], "mana": ["T009"] * 2,
                      "deck": ["T001"] * 6},
              {}, seed=898)
    plan = _Plan()
    _play(e, plan, "play:T1938")
    assert _hand_defns(e) == ["T001", "T001"]
    assert _in_graveyard(e, "T1938")


def test_pilot898_spell_after_only(rules):
    """T1939（spell 空）: spell_after だけで1枚引く。"""
    e = setup(rules, {"hand": ["T1939"], "mana": ["T009"] * 2,
                      "deck": ["T001"] * 6},
              {}, seed=898)
    plan = _Plan()
    _play(e, plan, "play:T1939")
    assert _hand_defns(e) == ["T001"]
    assert _in_graveyard(e, "T1939")
