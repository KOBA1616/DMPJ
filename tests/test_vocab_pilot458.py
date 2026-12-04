"""語彙パイロット第458弾: look_reorder
（pure 2件全件）。

「自分の山札の上からN枚を見る。その後、それを
好きな順序で（元に）戻す」が表せないとして
残っていた2件:
- dmc55-071 パルピィ・ゴービー: 出た時に上5枚を
  見て好きな順序で元に戻す（ブロッカー＋
  攻撃できない）。
- dmrp06-071 エターナル・ブレイン: 上2枚を見て
  好きな順序で戻してもよい＋唱えた後、墓地に
  置くかわりに手札に戻す。

センサス（rejects 1,865件を取り直し）: pure
1,717件（965家族）/ multi 130件 / 空 gaps 18件。
在範囲の pure 家族はすべて4件以下のロング
テール。第450・451・454・455・456・457弾で個別
評価して見送った候補（cost_sum_of_revealed /
spell_replay / shield_manipulation /
dokindam_gacha / victory_icon_filter /
climax_dorongo / doron_go / cancel_attack /
next_spell_cost_reduction / flying /
dynamic_name_reference_filter /
conditional_resummon /
once_per_turn_graveyard_summon_permission /
tamaseed_from_mana / compare_card_cost_to_count /
master_g_breaker / break_preparation /
cip_trigger_double / after_attack_destroy /
ignore_cannot_attack_abilities /
opponent_creature_entry_limit_two_per_turn /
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
first_turn_attack_trigger /
end_of_turn_bounce_total_cost_play_self /
civ_blocker / civilization_protection /
attack_limit_once_per_turn / forced_break /
enters_tapped_optional / conditional_require_
attack）と残置群（dm27-051 の発生源紐づけ、
dmr09-v01 の複合）は覆す根拠が無く再提案しない。
本弾で個別に評価して見送った候補:
- battle_win_power_difference（pure 2。
  dm35-013 / dm35-019。2件とも partial は骨格
  完備だが、未解決は「バトルに勝った時、負けた
  クリーチャーとのパワー差が4000以上なら
  ブレイク」の条件で、勝敗イベントの相手
  パワーを参照する条件形が未確立＝最小でない）
- reveal_hand（pure 2。dmrp10-080 は partial が
  text 断片のみで「このターン水クリーチャーは
  ブロックされない」も未構築、dmex12-dr6 の
  「手札を表向きにしてプレイする」は常在型の
  公開状態そのもので別機構）
- guardman_untap_variant（pure 2。攻撃先変更に
  自身のアンタップが連なる変種で、変更先の
  選択形が未確立）
- gachinko_reveal_trigger（pure 2。「見せた時」
  の誘発イベント自体が無い＝新機構）
- conditional_s_trigger（pure 2。dm26ex1-013 は
  他条項も未構築の複合、dm26ex2-025 は partial
  がほぼ空で同型でない）
- from_hand_trigger / played_free_trigger
  （各 pure 2。partial が断片・未構築で骨格
  完備でない）

選定根拠: look_reorder は2件とも未解決が
「見て好きな順序で戻す」条項に収まり、
dmc55-071 は partial が骨格完備（text 公式全文・
keywords 完備）で未解決はこの条項1件だけ。
dmrp06-071 は partial が text 断片のみだが、
もう1条項「墓地に置くかわりに手札に戻す」は
resolve_to の直接書きで変換可能と行の error に
明記済み（ラウンド189で確認）で、未解決の
語彙は本 gap だけである。
そして「見て好きな順序で戻す」部品はすべて
登録済みの確立形である: choose {from_top: N,
look: true, count: all, as: pile}（第452弾の
呪文面・登録済み dm23-026 等）で見て束縛し、
move {ref: pile, count: all, to: deck,
position: top, order: choose} で好きな順序で
上に戻す（order: choose は「2枚以上を山札に
置く時の並びをプレイヤーが決める」既存意味論。
登録済みにも position: top ＋ order: choose の
組み合わせがある）。同文面の登録先例
dmr19-015（上5枚を見て好きな順序で戻す）も
choose ＋ move {to: deck, position: top} の形。
rejects 側の notes（「見るだけの並べ替えを
表す語彙が無い」）はこれらの確立形以前の古い
記録＝第455・456・457弾と同じ「注記が古い
ドリフト」の型。よって結論は**ドリフト**
（追加語彙・エンジン・defs・スキーマ変更なし）。

形:
- dmc55-071: trigger {when: {event: move,
  to: bz, subject: self}, effect: [choose
  {from_top: 5, look, count: all, as: pile},
  move {ref: pile, to: deck, reason: return,
  position: top, order: choose}]}
  **補完あり: abilities のみ**
- dmrp06-071: spell = 同形（from_top: 2）＋
  カードフィールド resolve_to: hand。
  **補完あり: text（公式全文。partial は第2条項
  の断片のみ）＋spell＋resolve_to**

読みの固定:
- 「戻してもよい」（dmrp06-071）の may は
  move に付けない。見たカードは山札の上から
  離れておらず、並べ替えない＝元の順序で
  戻すことも order: choose の答えのうちで
  あるため、登録済み dm23-026（「残りを好きな
  順序で山札の上に戻してもよい」を素の move で
  表す）と同型に、任意性は順序の選択自体に
  含める。
- move の reason は同文面先例 dmr19-015 に
  合わせ return（「元に戻す」）。
- order: choose の発火条件は「異なる defn が
  2種以上」（ops.py の実装どおり）。同種だけの
  場合は順序が区別できないので判断自体が
  出ない（実挙動で判別）。

alias: dmc55-071 は dm13-039 / dmc34-040、
dmrp06-071 は dmr08-043（identity 実測で
canon はいずれも対象自身、aliases_for は
partial の source.aliases と一致、rejects に
独自行なし）。登録ブロッカーの確認:
rule_convert.split は dmc55-071 で
（['blocker', 'cannot_attack'], 条項文, []）＝
定型所有はキーワードのみ、dmrp06-071 で
None＝いずれもツール側ブロッカーなし。
対象は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
converted.yaml のいずれにも未登録
（第456弾の教訓どおり選定段階で照合済み）。

proto: T1273（dmc55-071 型）/ T1274
（dmrp06-071 型）。判別役は既存 proto を流用:
T874（水マナ役）/ T079・T153・T154・T198・
T287（水のバニラ＝山札の上の識別役）/
T002（フィラー）。

注意: 第455弾の作法で tests.conftest の setup を
使う（DMSIM_SKIP_CONVERTED を立て、proto
だけで測る）。
"""
import copy
import os

os.environ.setdefault("DMSIM_SKIP_CONVERTED", "1")

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

LOOK_MOVE = [
    {"op": "choose",
     "select": {"zone": "deck", "owner": "you", "from_top": 5,
                "look": True, "count": "all"},
     "as": "pile"},
    {"op": "move",
     "select": {"ref": "pile", "count": "all"},
     "to": "deck", "reason": "return", "position": "top",
     "order": "choose"},
]

NAME_A = "パルピィ・ゴービー"
TEXT_A = ("ブロッカー(相手クリーチャーが攻撃する時、この"
          "クリーチャーをタップして、その攻撃を阻止して"
          "もよい。その後、その相手クリーチャーとバトルする)\n"
          "このクリーチャーをバトルゾーンに出した時、自分の"
          "山札の上から５枚を見る。その後、それを好きな"
          "順序で元に戻す。\n"
          "このクリーチャーは攻撃することができない。")
FORM_A = {"name": NAME_A, "types": ["creature"],
          "civs": ["water"], "cost": 3, "power": 3000,
          "races": ["ゲル・フィッシュ"], "mana": 1,
          "text": TEXT_A,
          "keywords": ["blocker", "cannot_attack"],
          "abilities": [
              {"kind": "trigger",
               "when": {"event": "move", "to": "bz",
                        "subject": "self"},
               "effect": LOOK_MOVE}]}

NAME_B = "エターナル・ブレイン"
TEXT_B = ("自分の山札の上から２枚を見て、好きな順序で"
          "戻してもよい。\n"
          "この呪文を唱えた後、墓地に置くかわりに自分の"
          "手札に戻す。")
SPELL_B = [
    {"op": "choose",
     "select": {"zone": "deck", "owner": "you", "from_top": 2,
                "look": True, "count": "all"},
     "as": "pile"},
    {"op": "move",
     "select": {"ref": "pile", "count": "all"},
     "to": "deck", "reason": "return", "position": "top",
     "order": "choose"},
]
FORM_B = {"name": NAME_B, "types": ["spell"],
          "civs": ["water"], "cost": 2, "mana": 1,
          "text": TEXT_B, "resolve_to": "hand",
          "spell": SPELL_B}

CASES = (("T1273", FORM_A), ("T1274", FORM_B))


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1 or {},
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _arrange_deck(e, p, top_defns):
    """山札の上から top_defns の順に並べ替える
    （第177弾の作法）。"""
    rest = list(e.s.zones["deck"][p])
    chosen = []
    for dfn in top_defns:
        c = next(c for c in rest if e.s.cards[c].defn == dfn)
        rest.remove(c)
        chosen.append(c)
    e.s.zones["deck"][p] = chosen + rest
    return chosen


def _play_and_order(e, defn, order_answer, max_steps=400):
    """defn をプレイし、order_cards 判断では
    order_answer（オプション defn の並び順を返す
    関数）で答え、ターンが進む（相手の charge
    判断が来る）まで進める。移動の適用は判断への
    回答の次の advance で起き、自分の次のターン
    のドローで山札が動く前に止める必要がある。
    見た判断 kind の列を返す。"""
    seen = []
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended"
        seen.append(d["kind"])
        if e.s.turn != 1:
            return seen
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and any(
                k.startswith(f"play:{defn}") for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith(f"play:{defn}"))])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "order_cards":
            opt_defns = [e.s.cards[o["cid"]].defn
                         for o in d["options"]]
            want = order_answer(opt_defns)
            idx = [opt_defns.index(dfn_) for dfn_ in want]
            e.answer(idx)
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{defn} did not resolve")


# ---------- parse / validation ----------

def test_pilot458_proto_parse():
    for tid, form in CASES:
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "mana",
                  "text"):
            assert c[k] == form[k], (tid, k)
        for k in ("power", "races", "keywords", "abilities",
                  "resolve_to", "spell"):
            assert c.get(k) == form.get(k), (tid, k)
        parse_card(copy.deepcopy(c), TABLES)


def test_pilot458_form_parse():
    da = parse_card(copy.deepcopy({"id": "dmc55-x", **FORM_A}),
                    TABLES)
    trigs = [ab for ab in da.abilities if ab["kind"] == "trigger"]
    assert len(trigs) == 1
    assert trigs[0]["effect"] == LOOK_MOVE
    db = parse_card(copy.deepcopy({"id": "dmrp06-x", **FORM_B}),
                    TABLES)
    assert db.spell == SPELL_B
    assert db.resolve_to == "hand"


def test_pilot458_def_errors():
    def bad_a(mutate):
        form = {"id": "dmc55-x", **copy.deepcopy(FORM_A)}
        mutate(form)
        return form

    def bad_b(mutate):
        form = {"id": "dmrp06-x", **copy.deepcopy(FORM_B)}
        mutate(form)
        return form

    cases = [
        # select の未知キー
        bad_a(lambda f: f["abilities"][0]["effect"][0]
              ["select"].update({"from_topp": 5})),
        # move の未知 position
        bad_a(lambda f: f["abilities"][0]["effect"][1]
              .update({"position": "middle"})),
        # when の未知イベント
        bad_a(lambda f: f["abilities"][0]["when"]
              .update({"event": "arrive"})),
        # spell の未知 op
        bad_b(lambda f: f["spell"].append({"op": "lookk"})),
        # resolve_to の未知ゾーン
        bad_b(lambda f: f.update({"resolve_to": "moon"})),
        # choose の as 欠落
        bad_b(lambda f: f["spell"][0].pop("as")),
    ]
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- 実挙動: dmc55-071 型（T1273） ----------

TOP5 = ["T079", "T153", "T154", "T198", "T287"]


def test_a_reorder_top5(rules):
    """本ケース: 出た時に上5枚を見て、答えた順序
    （逆順）で元に戻る。山札の枚数は変わらず、
    6枚目以下も不変。order_cards 判断が実際に
    提示される。"""
    e = _build(rules,
               {"hand": ["T1273"], "mana": ["T874"] * 3,
                "deck": TOP5 + ["T001"] * 5},
               {"deck": ["T001"] * 10})
    _arrange_deck(e, 0, TOP5)
    deck_n = len(e.zlist("deck", 0))
    sixth = _defns(e, "deck", 0)[5]
    seen = _play_and_order(
        e, "T1273", lambda opts: list(reversed(opts)))
    assert "order_cards" in seen
    assert "T1273" in _defns(e, "bz", 0)
    assert _defns(e, "deck", 0)[:5] == list(reversed(TOP5))
    assert _defns(e, "deck", 0)[5] == sixth
    assert len(e.zlist("deck", 0)) == deck_n


def test_a_keep_original_order(rules):
    """判別: 「好きな順序」には元の順序のまま戻す
    ことも含まれる（答えが恒等なら山札は不変）。"""
    e = _build(rules,
               {"hand": ["T1273"], "mana": ["T874"] * 3,
                "deck": TOP5 + ["T001"] * 5},
               {"deck": ["T001"] * 10})
    _arrange_deck(e, 0, TOP5)
    before = _defns(e, "deck", 0)
    _play_and_order(e, "T1273", lambda opts: list(opts))
    assert _defns(e, "deck", 0) == before


# ---------- 実挙動: dmrp06-071 型（T1274） ----------

def test_b_reorder_top2_and_returns_to_hand(rules):
    """本ケース: 上2枚を見て入れ替えて戻し、呪文は
    墓地ではなく手札に戻る（resolve_to: hand の
    判別）。山札の枚数は変わらない。"""
    e = _build(rules,
               {"hand": ["T1274"], "mana": ["T874"] * 2,
                "deck": ["T079", "T153"] + ["T001"] * 8},
               {"deck": ["T001"] * 10})
    _arrange_deck(e, 0, ["T079", "T153"])
    deck_n = len(e.zlist("deck", 0))
    seen = _play_and_order(
        e, "T1274", lambda opts: list(reversed(opts)))
    assert "order_cards" in seen
    assert _defns(e, "deck", 0)[:2] == ["T153", "T079"]
    assert len(e.zlist("deck", 0)) == deck_n
    assert "T1274" in _defns(e, "hand", 0)
    assert "T1274" not in _defns(e, "graveyard", 0)


def test_b_same_defn_no_order_decision(rules):
    """判別: 上2枚が同種だけなら順序が区別できない
    ため order_cards 判断は出ないが、解決は進み
    呪文は手札に戻る。"""
    e = _build(rules,
               {"hand": ["T1274"], "mana": ["T874"] * 2,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 10})
    _arrange_deck(e, 0, ["T002", "T002"])
    seen = _play_and_order(
        e, "T1274", lambda opts: list(opts))
    assert "order_cards" not in seen
    assert "T1274" in _defns(e, "hand", 0)
    assert "T1274" not in _defns(e, "graveyard", 0)
