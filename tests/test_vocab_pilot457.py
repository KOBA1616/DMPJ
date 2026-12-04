"""語彙パイロット第457弾: leave_bz_replacement_vs_opponent_spells
（pure 2件全件）。

「相手の呪文の効果でこのクリーチャーがバトルゾーンから
離れる時、バトルゾーンから離れずにとどまる」が表せない
として残っていた2件:
- dm17-013 ギガデウス: この1条項だけのクリーチャー。
- dm17-s02 悪魔神ゲドラ: 進化＋W・ブレイカー＋この条項。

センサス（rejects 1,867件を取り直し）: pure 1,719件
（967家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下のロングテール。第450・451・
454・455・456弾で個別評価して見送った候補
（cost_sum_of_revealed / spell_replay /
shield_manipulation / dokindam_gacha /
victory_icon_filter / climax_dorongo / doron_go /
cancel_attack / next_spell_cost_reduction / flying /
dynamic_name_reference_filter / conditional_
resummon / once_per_turn_graveyard_summon_
permission / tamaseed_from_mana / compare_card_
cost_to_count / master_g_breaker / break_
preparation / cip_trigger_double / after_attack_
destroy / ignore_cannot_attack_abilities /
attack_chance / all_civs_treatment / exclude_ref /
power_comparison / opponent_random_choice /
opponent_reveal_choice / majibomber /
broken_shields_no_s_trigger / copy_abilities /
cost_matching_selection / effect_negation /
negate_effects / negate_cannot_attack /
ignore_abilities / opponent_choice_branch /
per_civilization_selection / historic_field /
wd_field / dg_field / dm_field / joe / j_o_e /
shield_event_condition / evolve_from_self_cost_
reduce / power_set / shield_force_filter /
first_turn_attack_trigger / end_of_turn_bounce_
total_cost_play_self）と残置群（dm27-051 の
発生源紐づけ、dmr09-v01 の複合、第455弾で次点と
した opponent_creature_entry_limit_two_per_turn
＝両行とも partial が無く全面構築が要る）は覆す
根拠が無く再提案しない。本弾で個別に評価して
見送った候補:
- civ_blocker（pure 2。promoy1-014 / 015。文明
  限定ブロッカーに加え「その文明とのバトルに
  負けても墓地に置かれない」のバトル敗北置換が
  未構築で、未解決が本 gap に収まらない）
- civilization_protection（pure 2。dm25-031 は
  自分と同文明、dm25-041 は自分のクリーチャー
  全体と同文明と、参照対象が2件で異なり同型で
  ない。かつ同文明照合のフィルタは未確立）
- attack_limit_once_per_turn（pure 2。dm23bd7-012
  はツインパクト呪文面＋ドロー/捨て誘発＋捨てた
  呪文の無償詠唱誘発まで未構築の複合で本弾より
  重い）
- forced_break（pure 2。dm32-024 は「そうした
  場合」の連鎖2条項、dm32-033 は離脱時の相手の
  シールド化が別機構で同型でない）
- enters_tapped_optional / conditional_require_
  attack（各 pure 2。両行とも partial が無く
  全面構築が要る上、もう1条項ずつ未検証の形を
  含む）

選定根拠: 2件とも partial が骨格完備（text 公式
全文、dm17-s02 は evolve_from・keywords まで完備）
で、未解決は unsupported の本 gap 1件（同一文面の
条項）だけ。そしてこの条項は第230弾で実装済みの
確立形そのものである: mod no_leave の辞書キー
by_opp_spell（移動イベントの効果帰属＝基盤B1の
by / cause_kind で「相手が解決した呪文による移動
だけ」を止める）。第230弾の proto T617 は本条項と
同文面で検証され、ラウンド266では同文面の実カード
5件（promoy6-003 の「自分の他の闇のクリーチャー
が…離れる時…とどまる」等）が static {mod:
{no_leave: {by_opp_spell: true}}} で登録済み。
rejects 側の partial の notes（「原因で絞る置換が
書けないため unsupported に残した」）は第230弾
以前の古い記録で、語彙は既にある（第455・456弾と
同じ型）。よって結論は**ドリフト**（追加語彙・
エンジン・defs・スキーマ変更なし）。

形（両件とも static 1件）:
[{kind: static, affects: self,
  mod: {no_leave: {by_opp_spell: true}}}]

読みの固定（第230弾の実挙動どおり、本弾でも判別）:
止まるのは「相手プレイヤーが解決した呪文の効果」
による移動だけ（破壊でもバウンスでも）。自分の
呪文・相手のクリーチャーの能力・バトル敗北・
状況起因（帰属なし）は通る。affects: self なので
隣の味方は守られない。

**補完あり: 両件とも abilities のみ**
（text・keywords・evolve_from は partial の時点で
公式全文・完備）。
alias: dm17-013 は promoy4-035（identity 実測で
canon は対象自身、aliases_for はこの1件で partial
の source.aliases と一致、rejects に独自行なし）。
dm17-s02 は alias 無し（canon は対象自身）。
登録ブロッカーの確認: rule_convert.split は
dm17-013 で None、dm17-s02 で（['double_breaker'],
条項文, []）を返し、定型所有はキーワードのみ＝
ツール側ブロッカーなし。対象は real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / converted.yaml のいずれにも
未登録（proto のヒットは T255 の text 内の
「dm17-013 型」という参照のみ）。

proto: T1271（dm17-013 型）/ T1272（dm17-s02 型）。
判別役は既存 proto を流用: T006（相手破壊呪文）/
T140（相手バウンス呪文）/ T256（相手破壊呪文・
パワー無制限）/ T620（自分の破壊呪文）/ T621
（相手の破壊能力獣）/ T397（バトル役）/
T551・T872・T874（マナ役）。

注意: 第455弾の作法で tests.conftest の setup を使う
（DMSIM_SKIP_CONVERTED を立て、proto だけで測る）。
"""
import copy
import os

os.environ.setdefault("DMSIM_SKIP_CONVERTED", "1")

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

STATIC = {"kind": "static", "affects": "self",
          "mod": {"no_leave": {"by_opp_spell": True}}}

NAME_A = "ギガデウス"
TEXT_A = ("相手の呪文の効果でこのクリーチャーがバトルゾーンから"
          "離れる時、バトルゾーンから離れずにとどまる。")
FORM_A = {"name": NAME_A, "types": ["creature"],
          "civs": ["darkness"], "cost": 5, "power": 3000,
          "races": ["キマイラ"], "mana": 1, "text": TEXT_A,
          "abilities": [STATIC]}

NAME_B = "悪魔神ゲドラ"
TEXT_B = ("進化-自分のデーモン・コマンド１体の上に置く。\n"
          "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)\n"
          "相手の呪文の効果でこのクリーチャーがバトルゾーンから"
          "離れる時、バトルゾーンから離れずにとどまる。")
FORM_B = {"name": NAME_B, "types": ["creature", "evolution"],
          "civs": ["darkness"], "cost": 6, "power": 7000,
          "races": ["デーモン・コマンド"], "mana": 1,
          "evolve_from": {"races": ["デーモン・コマンド"]},
          "text": TEXT_B, "keywords": ["double_breaker"],
          "abilities": [STATIC]}

CASES = (("T1271", FORM_A), ("T1272", FORM_B))


def _rules():
    return load_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cast(e, caster, spell, target_defn, max_steps=160):
    """spell を唱えて target を選び、解決が終わる
    （呪文が唱えた側の墓地に落ちる）まで進める。"""
    for _ in range(max_steps):
        if spell in _defns(e, "graveyard", caster):
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and any(
                k.startswith(f"play:{spell}") for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith(f"play:{spell}"))])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            pk = next((i for i, k in enumerate(keys)
                       if target_defn in k), None)
            e.answer([pk] if pk is not None
                     else list(range(d["min"])))
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{spell} did not resolve")


def _settle(e, steps=12):
    for _ in range(steps):
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))


# ---------- parse / validation ----------

def test_pilot457_proto_parse():
    for tid, form in CASES:
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities"):
            assert c[k] == form[k], (tid, k)
        for k in ("keywords", "evolve_from"):
            assert c.get(k) == form.get(k), (tid, k)
        d = parse_card(copy.deepcopy(c), TABLES)
        # double_breaker は parse で static に展開される
        # （書かれた形の abilities は static 1件ちょうど）
        statics = [ab for ab in d.abilities
                   if ab["kind"] == "static"
                   and "no_leave" in ab.get("mod", {})]
        assert len(statics) == 1
        assert statics[0]["affects"] == "self"
        assert statics[0]["mod"] == {"no_leave": {"by_opp_spell": True}}


def test_pilot457_form_parse():
    for tid, form in CASES:
        d = parse_card(copy.deepcopy({"id": "dm17-x", **form}), TABLES)
        statics = [ab for ab in d.abilities
                   if ab["kind"] == "static"
                   and "no_leave" in ab.get("mod", {})]
        assert len(statics) == 1
        assert statics[0]["affects"] == "self"
        assert statics[0]["mod"] == {
            "no_leave": {"by_opp_spell": True}}


def test_pilot457_def_errors():
    def bad(mutate):
        form = {"id": "dm17-x", **copy.deepcopy(FORM_A)}
        mutate(form)
        return form

    cases = [
        # no_leave の未知キー
        bad(lambda f: f["abilities"][0]["mod"].update(
            {"no_leave": {"by_opp_spelll": True}})),
        # no_leave の値が bool でない
        bad(lambda f: f["abilities"][0]["mod"].update(
            {"no_leave": {"by_opp_spell": 1}})),
        # no_leave が文字列
        bad(lambda f: f["abilities"][0]["mod"].update(
            {"no_leave": "yes"})),
        # 未知の mod キー
        bad(lambda f: f["abilities"][0]["mod"].update(
            {"no_leav": True})),
        # 未知の ability kind
        bad(lambda f: f["abilities"][0].update(
            {"kind": "statik"})),
    ]
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- 実挙動: dm17-013 型（T1271） ----------

def test_a_opponent_destroy_spell_does_not_remove():
    """本ケース: 相手の破壊呪文（T006）では離れない。"""
    e = setup(_rules(), {"bz": ["T1271"]},
              {"hand": ["T006"],
               "mana": ["T551", "T551", "T551"]})
    _cast(e, 1, "T006", "T1271")
    _settle(e)
    assert "T1271" in _defns(e, "bz", 0)
    assert "T1271" not in _defns(e, "graveyard", 0)


def test_a_opponent_bounce_spell_does_not_remove():
    """判別: 破壊でなくバウンス（T140 で手札に戻す）
    相手の呪文でも離れない（「離れる」全般）。"""
    e = setup(_rules(), {"bz": ["T1271"]},
              {"hand": ["T140"],
               "mana": ["T874", "T001", "T001"]})
    _cast(e, 1, "T140", "T1271")
    _settle(e)
    assert "T1271" in _defns(e, "bz", 0)
    assert "T1271" not in _defns(e, "hand", 0)


def test_a_ally_not_protected():
    """判別: affects: self なので、隣の無防備な味方は
    相手の呪文で破壊される（本人だけが残る）。"""
    e = setup(_rules(), {"bz": ["T1271", "T001"]},
              {"hand": ["T006"],
               "mana": ["T551", "T551", "T551"]})
    _cast(e, 1, "T006", "T001")
    _settle(e)
    assert "T001" in _defns(e, "graveyard", 0)
    assert "T1271" in _defns(e, "bz", 0)


def test_a_own_spell_removes():
    """判別: 自分の呪文（T620）の効果では離れる。"""
    e = setup(_rules(), {"bz": ["T1271"], "hand": ["T620"],
                         "mana": ["T551", "T551", "T551"]}, {})
    _cast(e, 0, "T620", "T1271")
    _settle(e)
    assert "T1271" in _defns(e, "graveyard", 0)


def test_a_opponent_ability_removes():
    """判別: 相手のクリーチャーの能力（cause_kind=
    ability、T621 の出た時破壊）では離れる。"""
    e = setup(_rules(), {"bz": ["T1271"]},
              {"hand": ["T621"],
               "mana": ["T551", "T551", "T551"]})
    for _ in range(160):
        if "T1271" in _defns(e, "graveyard", 0):
            break
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and any(
                k.startswith("play:T621") for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("play:T621"))])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            pk = next((i for i, k in enumerate(keys)
                       if "T1271" in k), None)
            e.answer([pk] if pk is not None
                     else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1271" in _defns(e, "graveyard", 0)


def test_a_battle_loss_removes():
    """判別: バトル敗北（帰属なし）では離れる。"""
    e = setup(_rules(), {"bz": ["T1271"]}, {"bz": ["T397"]})
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1271")
    for _ in range(160):
        if "T1271" in _defns(e, "graveyard", 0):
            break
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 1:
            e.s.cards[cid].tapped = True
            ak = next((k for k in keys if "T1271" in k), None)
            e.answer([keys.index(ak)] if ak
                     else [keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1271" in _defns(e, "graveyard", 0)


# ---------- 実挙動: dm17-s02 型（T1272、進化） ----------

def test_b_opponent_destroy_spell_does_not_remove():
    """本ケース: 進化クリーチャーでも、相手の破壊呪文
    （T256、パワー無制限）では離れない。"""
    e = setup(_rules(), {"bz": ["T1272"]},
              {"hand": ["T256"],
               "mana": ["T872", "T001", "T001"]})
    _cast(e, 1, "T256", "T1272")
    _settle(e)
    assert "T1272" in _defns(e, "bz", 0)
    assert "T1272" not in _defns(e, "graveyard", 0)


def test_b_opponent_bounce_spell_does_not_remove():
    """判別: 進化クリーチャーでも、相手のバウンス
    呪文（T140）では離れない。"""
    e = setup(_rules(), {"bz": ["T1272"]},
              {"hand": ["T140"],
               "mana": ["T874", "T001", "T001"]})
    _cast(e, 1, "T140", "T1272")
    _settle(e)
    assert "T1272" in _defns(e, "bz", 0)
    assert "T1272" not in _defns(e, "hand", 0)
