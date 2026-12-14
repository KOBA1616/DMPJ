# -*- coding: utf-8 -*-
"""語彙パイロット第904弾: grant_tap_reduce（呪文へのハイパーエナジー付与）— 新規語彙。

対象 dm24ex3-rp4s06「陽炎の精霊メルキウス」（pure 1、gap grant_hyper_energy、
alias dm24ex3-rp4sec07 / dm24rp4-s06 / dm24rp4-sec07）。partial は他の3条項
が銀行済み（ジャストダイバー誘発、出た時 pile 誘発、ターン終了時アンタップ
誘発）。第4条項「各ターンに一度、自分が唱える呪文に「ハイパーエナジー」を
与えてもよい」だけが新語彙を要する。

選定（rejects 617件を再センサス。統合作業ブランチ、HEAD 0dc67c8a 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113、aura 109、
dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game
23、duelist_link 20、outside_game 12、pandora_shift 4、
reversal_strike_hyperdimensional 3、dragheart_equip 2、
hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
dragheart_from_hyperspatial 1、aura_filter 1、outside_game_pack 1、
outside_game_music 1、cast_aura_from_graveyard 1）。victory_icon_filter /
climax_dorongo は消滅済み（climax_dorongo 1行は第900弾の記録では却下継続
だが、センサスではゴッド・リンク外し＋出場制限の複合として扱う）。
却下継続: copy_abilities (2、非均一）、master_j_tornado (2、GR含むため
範囲外）、king_cell (2、新タイプ＋合体）、venue_reference (2、データ欠落）、
ignore_spell_effects＋infinite_cost_power (2、多重・partial null）、
ore_evolution (1、物理ギミック）、look_replacement (1、見るイベント無し）、
multicolor_mana_buso (1、ドラグハート含む）、soul_evolution (1、別機構）、
trigger_negation (1)／effect_negation (1)／cancel_spell_effect_on_cast (1、
negate 系は非均一）、enters_replacement (1、超次元）、wd_field (1、反転機構）、
double_power (1、第2条項が他カードのテキスト改変）、
battle_power_external_count (1、実在の登録者数）、janken_text_filter (1、
ガチンコ・ジャッジのみ）、extra_turn_restriction (1、公式データに ??? を
含むため正確に表せない）、super_s_back (1、ドラグハート条項を含むため
範囲外）、forbidden (1、禁断機構そのもの）、puzzle (1、現実のパズル要素で
表せない）、spell_counter (1、呪文効果の無効化は negate 系で重い）、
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
discard 自体が未実装の前提債務あり）、oni_time (1、鬼タイム条件の上書き旗。
鬼タイム機構そのものが未実装のため見送り）、final_revolution_game_used
(1、ゲーム中の使用記録＋「ゲームに負けない」＋離れない防止の複合で重い
ため見送り）。
候補として残す：oni_time (1、dmex10-024）、final_revolution_game_used
(1、dm26rp2-dm001）。

設計：既存 mod `cost_may` の前例をなぞる。新 mod キー `grant_tap_reduce`
{amount, once?, must?}（第900弾の cost_may と同形の検証）。Melkius の
static は手札の呪文全体に付与する（affects {owner: you, zone: hand,
filter: {types: [spell]}}）。付与は chars に集約され（cost_may と同形。
src_of で発生源の cid を付け、once は turn_counters の
`grant_tap_reduce:{src}` で追跡）、h_play の支払い経路で諮問する
（cast イベントは支払い後に発火するため誘発形では間に合わない。
第900弾の docstring でも同じ見立て）。諮問はタップ段階の直前で、
must なら確認せず適用、そうでなければ [{key: grant}, {key: normal}] の
choose_cards で訊く。付与された amount はタップ段階と最終コスト計算に
渡す（_tap_reduced の extra 引数）。ハイパーエナジーはキーワード1つ
のため、印刷 tap_reduce と付与は合算せず max で取る（2つ目の付与で
4少なくなることはない）。_can_play_face の見積もりにも付与の最大
amount を渡す（_tap_reduced は tapped=None の時に最大タップで見積もる
既存の挙動のため、付与があればその分だけ安い見積もりになる）。新規
state フィールドなし、Rust は従来どおり stale（cost_may / tap_reduce
の参照なし）。

提出形 FORM_904 は partial の3誘発＋付与 static（テキスト順で出た時誘発
とターン終了時誘発の間に挿入）。alias の見込み: dm24ex3-rp4sec07 /
dm24rp4-s06 / dm24rp4-sec07（partial の source.aliases。round 側で照合
すること）。

proto T1968（dm24ex3-rp4s06 形＝partial＋付与 static）/T1969（試験呪文・
コスト6）/T1970（タップ役・コスト2）/T1971（タップ役・コスト5）/
T1972（試験呪文2・コスト4・下限0の試験）/T1973（hyper_energy キーワード
付き呪文・対照）。判別役：T001（自然・マナ1。T005 は火・W・ブレイカーのため
使わない）。

テスト駆動の注意：ask は選択肢が一意なら決定を出さない（core.py:1341）
ため、pay_mana は seen ではなくタップ枚数で確かめる。ターン1にドローは
ない。charge は各ターンの最初に来る。解決後の main 決定に答えてから
戻ると main を pass して次ターンへ進むため、_drive は解決後の main で
止める。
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

TEXT_904 = ("ブロッカー\n"
            "ジャストダイバー\n"
            "このクリーチャーが出た時、自分の山札の上から３枚を表向きにする。その中から好きな枚数の呪文を手札に加え、残りを好きな順序で山札の下に置く。\n"
            "各ターンに一度、自分が唱える呪文に「ハイパーエナジー」を与えてもよい。（その呪文を唱える時、コストが異なる自分のクリーチャーを好きな数タップしてもよい。こうしてタップしたクリーチャー１体につき、その呪文のコストを２少なくする。ただし、コストは０以下にはならない）\n"
            "各ターンの終わりに、このクリーチャーをアンタップする。")

JUST_DIVER_904 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [{"op": "modify", "select": {"ref": "self"},
                "mod": {"deny": ["be_chosen", "be_attacked"]},
                "duration": "until_next_own_turn_start"}],
}

ENTER_904 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 3,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "move",
         "select": {"ref": "pile", "filter": {"types": ["spell"]},
                    "count": "any"},
         "to": "hand", "reason": "return"},
        {"op": "move", "select": {"ref": "pile", "count": "all"},
         "to": "deck", "reason": "put", "position": "bottom"},
    ],
}

GRANT_904 = {
    "kind": "static",
    "affects": {"owner": "you", "zone": "hand",
                "filter": {"types": ["spell"]}},
    "mod": {"grant_tap_reduce": {"amount": 2, "once": True}},
}

TURN_END_904 = {
    "kind": "trigger",
    "when": {"event": "turn_end"},
    "effect": [{"op": "untap", "select": {"ref": "self"}}],
}

FORM_1968 = {
    "id": "T1968", "name": "試験・陽炎の精霊メルキウス",
    "types": ["creature"], "civs": ["light", "water"],
    "cost": 4, "mana": 1, "power": 4000,
    "races": ["エンジェル・コマンド"],
    "keywords": ["blocker"],
    "text": TEXT_904,
    "abilities": [copy.deepcopy(JUST_DIVER_904), copy.deepcopy(ENTER_904),
                  copy.deepcopy(GRANT_904), copy.deepcopy(TURN_END_904)],
}

FORM_1969 = {
    "id": "T1969", "name": "試験・呪文",
    "types": ["spell"], "civs": ["nature"],
    "cost": 6, "mana": 1,
    "spell": [{"op": "draw", "count": 1}],
    "text": "カードを１枚引く。",
}

FORM_1970 = {
    "id": "T1970", "name": "試験・タップ役コスト2",
    "types": ["creature"], "civs": ["nature"],
    "cost": 2, "mana": 1, "power": 1000,
    "races": ["テスト"],
    "text": "",
}

FORM_1971 = {
    "id": "T1971", "name": "試験・タップ役コスト5",
    "types": ["creature"], "civs": ["nature"],
    "cost": 5, "mana": 1, "power": 1000,
    "races": ["テスト"],
    "text": "",
}

FORM_1972 = {
    "id": "T1972", "name": "試験・呪文2",
    "types": ["spell"], "civs": ["nature"],
    "cost": 4, "mana": 1,
    "spell": [{"op": "draw", "count": 1}],
    "text": "カードを１枚引く。",
}

FORM_1973 = {
    "id": "T1973", "name": "試験・ハイパーエナジー持ち呪文",
    "types": ["spell"], "civs": ["nature"],
    "cost": 6, "mana": 1, "keywords": ["hyper_energy"],
    "spell": [{"op": "draw", "count": 1}],
    "text": ("ハイパーエナジー（この呪文を唱える時、コストが異なる自分のクリーチャーを"
             "好きな数タップしてもよい。こうしてタップしたクリーチャー１体につき、この呪文の"
             "コストを２少なくする。ただし、コストは０以下にはならない）\n"
             "カードを１枚引く。"),
}

FORMS = {"T1968": FORM_1968, "T1969": FORM_1969, "T1970": FORM_1970,
         "T1971": FORM_1971, "T1972": FORM_1972, "T1973": FORM_1973}


# ---------- 駆動 ----------

def _drive(e, spells, grant=None, max_steps=900):
    """spells の順に main から唱える。grant は付与の諮問への答えの列
    （0=grant、1=normal。既定はすべて grant）。タップ段階の choose_cards
    はタップ役（T1970/T1971）だけを選び、残っていなければ空で答える
    （Melkius 自身はタップ対象に入るがタップしない）。
    唱え終わったら解決後の main/attack/charge 決定で答えずに戻る
    （答えて pass すると main を過ぎて次ターンへ進んでしまう。第901弾の
    罠。手札が空だと解決後の main は pass 1つだけになり自動回答される
    ため、attack 決定で止まる）。charge は各ターンの最初に来るため
    pass で進める。pay_mana は選択肢が1通りなら決定を出さない
    （core.py:1341）ため、支払いは seen ではなくタップ枚数で確かめる。"""
    seen = []
    grant = list(grant or [])
    pending = list(spells)
    gi = 0
    played = 0
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return seen
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if played >= len(spells) and kind in ("main", "attack", "charge"):
            return seen
        if kind == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "main":
            if pending and f"play:{pending[0]}" in keys:
                e.answer([keys.index(f"play:{pending.pop(0)}")])
                seen.append("play")
                played += 1
                continue
            raise AssertionError(
                f"spell not offered: {pending[0] if pending else None} in {keys}")
        if kind == "choose_cards" and sorted(keys) == ["grant", "normal"]:
            seen.append("grant_ask")
            ans = grant[gi] if gi < len(grant) else 0
            gi += 1
            e.answer([ans])
            continue
        if kind == "choose_cards":
            seen.append("choose_cards")
            # タップ段階: タップ役（T1970/T1971）だけをタップする。Melkius
            # 自身もタップ対象に入るが、ここではタップしない。タップ役が
            # 残っていなければ空で答えてタップを終える。
            for idx, k in enumerate(keys):
                if ":T1970:" in k or ":T1971:" in k:
                    e.answer([idx])
                    break
            else:
                e.answer([])
            continue
        if kind == "pay_mana":
            seen.append("pay_mana")
            e.answer([0])
            continue
        if "yes" in keys and "no" in keys:
            seen.append("yes_no")
            e.answer([keys.index("yes")])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
            continue
        e.answer(list(range(d.get("min", 0))))
        seen.append(kind)
    raise AssertionError("drive did not settle")


def _zone_defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped(e, zone, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist(zone, p)
            if e.s.cards[c].defn == defn]


# ---------- 形 ----------

def test_pilot904_proto_form():
    for cid, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, cid).items()
                if k != "source"} == form, cid


def test_pilot904_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot904_form_matches_json_schema():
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


def test_pilot904_bad_grant_forms():
    bad = copy.deepcopy(FORM_1968)
    bad["abilities"][2]["mod"]["grant_tap_reduce"]["amount"] = 0
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1968)
    bad["abilities"][2]["mod"]["grant_tap_reduce"]["amount"] = "2"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1968)
    bad["abilities"][2]["mod"]["grant_tap_reduce"]["once"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1968)
    bad["abilities"][2]["mod"]["grant_tap_reduce"]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot904_granted(rules):
    """付与ありで2体タップ→コスト6−4=2で唱える。マナ6枚のうち2枚タップ、
    4枚残る。付与の諮問は1回、タップの諮問は2回。"""
    e = setup(rules,
              {"bz": ["T1968", "T1970", "T1971"], "hand": ["T1969"],
               "mana": ["T001"] * 6, "deck": ["T001"] * 15},
              {"bz": [], "deck": ["T001"] * 15}, seed=904)
    seen = _drive(e, ["T1969"])
    assert seen.count("grant_ask") == 1
    # タップの諮問は3回: タップ役2体＋タップ役が残っていない時の空回答。
    assert seen.count("choose_cards") == 3
    assert _zone_defns(e, "hand", 0) == ["T001"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [False] * 4 + [True] * 2
    assert _tapped(e, "bz", 0, "T1970") == [True]
    assert _tapped(e, "bz", 0, "T1971") == [True]


def test_pilot904_declined(rules):
    """付与を断れば（normal を選べば）全額6で唱える。タップ役はタップ
    されず、マナ6枚がすべてタップされる。"""
    e = setup(rules,
              {"bz": ["T1968", "T1970", "T1971"], "hand": ["T1969"],
               "mana": ["T001"] * 6, "deck": ["T001"] * 15},
              {"bz": [], "deck": ["T001"] * 15}, seed=904)
    seen = _drive(e, ["T1969"], grant=[1])
    assert seen.count("grant_ask") == 1
    assert seen.count("choose_cards") == 0
    assert _zone_defns(e, "hand", 0) == ["T001"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [True] * 6
    assert _tapped(e, "bz", 0, "T1970") == [False]
    assert _tapped(e, "bz", 0, "T1971") == [False]


def test_pilot904_once(rules):
    """同じターン2枚目は付与なし。T1969 を 2 で唱え、T1972 を全額4で唱える。
    マナ6枚がすべてタップされる。付与の諮問は最初の1回だけ。"""
    e = setup(rules,
              {"bz": ["T1968", "T1970", "T1971"], "hand": ["T1969", "T1972"],
               "mana": ["T001"] * 6, "deck": ["T001"] * 15},
              {"bz": [], "deck": ["T001"] * 15}, seed=904)
    seen = _drive(e, ["T1969", "T1972"])
    assert seen.count("grant_ask") == 1
    # 1枚目のタップの諮問3回。2枚目にはタップ段階が無い。
    assert seen.count("choose_cards") == 3
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [True] * 6


def test_pilot904_no_melkius(rules):
    """Melkius 不在では付与の諮問は出ず、タップ段階も無く全額6で唱える。"""
    e = setup(rules,
              {"bz": ["T1970", "T1971"], "hand": ["T1969"],
               "mana": ["T001"] * 6, "deck": ["T001"] * 15},
              {"bz": [], "deck": ["T001"] * 15}, seed=904)
    seen = _drive(e, ["T1969"])
    assert seen.count("grant_ask") == 0
    assert seen.count("choose_cards") == 0
    assert _zone_defns(e, "hand", 0) == ["T001"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [True] * 6
    assert _tapped(e, "bz", 0, "T1970") == [False]
    assert _tapped(e, "bz", 0, "T1971") == [False]


def test_pilot904_printed_tap_reduce(rules):
    """印刷 tap_reduce 持ちの呪文には付与の諮問は出ない。タップ段階は
    印刷の tap_reduce: 2 で動き、コスト6−4=2で唱える。"""
    e = setup(rules,
              {"bz": ["T1968", "T1970", "T1971"], "hand": ["T1973"],
               "mana": ["T001"] * 6, "deck": ["T001"] * 15},
              {"bz": [], "deck": ["T001"] * 15}, seed=904)
    seen = _drive(e, ["T1973"])
    assert seen.count("grant_ask") == 0
    # タップの諮問は3回: タップ役2体＋タップ役が残っていない時の空回答。
    assert seen.count("choose_cards") == 3
    assert _zone_defns(e, "hand", 0) == ["T001"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [False] * 4 + [True] * 2


def test_pilot904_floor_zero(rules):
    """コスト4の呪文に2体タップで 4−4=0。下限0で唱えられ、文明の支払い
    としてマナ1枚だけがタップされる（112.2b）。マナは1枚しかないため、
    _can_play_face の見積もりに付与が含まれていることも確かめている。"""
    e = setup(rules,
              {"bz": ["T1968", "T1970", "T1971"], "hand": ["T1972"],
               "mana": ["T001"], "deck": ["T001"] * 15},
              {"bz": [], "deck": ["T001"] * 15}, seed=904)
    seen = _drive(e, ["T1972"])
    assert seen.count("grant_ask") == 1
    # タップの諮問は3回: タップ役2体＋タップ役が残っていない時の空回答。
    assert seen.count("choose_cards") == 3
    assert _zone_defns(e, "hand", 0) == ["T001"]
    assert sorted(_tapped(e, "mana", 0, "T001")) == [True]
    assert _tapped(e, "bz", 0, "T1970") == [True]
    assert _tapped(e, "bz", 0, "T1971") == [True]


def test_pilot904_avail(rules):
    """_grant_tap_reduce_avail は Melkius 在場で1件（発生源付き）を返し、
    不在では空、once 印を付けると空になる。"""
    e = setup(rules,
              {"bz": ["T1968"], "hand": ["T1969"],
               "mana": ["T001"] * 6, "deck": ["T001"] * 15},
              {"bz": [], "deck": ["T001"] * 15}, seed=904)
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T1969")
    src = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1968")
    avail = e._grant_tap_reduce_avail(cid, None)
    assert len(avail) == 1 and avail[0]["amount"] == 2 \
        and avail[0]["once"] is True and avail[0]["src"] == src
    e.s.turn_counters[f"grant_tap_reduce:{src}"] = 1
    assert e._grant_tap_reduce_avail(cid, None) == []

    e2 = setup(rules,
               {"bz": [], "hand": ["T1969"],
                "mana": ["T001"] * 6, "deck": ["T001"] * 15},
               {"bz": [], "deck": ["T001"] * 15}, seed=904)
    cid2 = next(c for c in e2.zlist("hand", 0)
                if e2.s.cards[c].defn == "T1969")
    assert e2._grant_tap_reduce_avail(cid2, None) == []
