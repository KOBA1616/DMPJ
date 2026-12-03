"""語彙パイロット第456弾: race_declaration（pure 2件全件）。

「種族をひとつ選ぶ。選んだ種族の自分のクリーチャーを
好きな数〜。その後、その数以下の相手のクリーチャーを〜」
が表せないとして残っていた2件:
- dmx08-009 トラップ・コミューン: 選んだ種族の自分の
  クリーチャーを好きな数破壊し、その数以下の相手の
  クリーチャーを破壊する。
- dmx11-082 ハイドロ・コミューン: 同じ構造で、破壊
  ではなく持ち主の手札に戻す。

センサス（rejects 1,869件を取り直し）: pure 1,721件
（967家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下のロングテール。第450・451・
454・455弾で個別評価して見送った候補（cost_sum_of_
revealed / spell_replay / shield_manipulation /
dokindam_gacha / victory_icon_filter / climax_
dorongo / doron_go / cancel_attack / next_spell_
cost_reduction / flying / dynamic_name_reference_
filter / conditional_resummon / once_per_turn_
graveyard_summon_permission / tamaseed_from_mana /
compare_card_cost_to_count / master_g_breaker /
break_preparation / cip_trigger_double /
after_attack_destroy / ignore_cannot_attack_
abilities / attack_chance / all_civs_treatment /
exclude_ref / power_comparison / opponent_random_
choice / opponent_reveal_choice / majibomber /
broken_shields_no_s_trigger）と残置群（dm27-051 の
発生源紐づけ、dmr09-v01 の複合）は覆す根拠が無く
再提案しない。第455弾で次点とした opponent_creature_
entry_limit_two_per_turn（両行とも partial が無く
全面構築が要る）も本弾では扱わない。本弾で個別に
評価して見送った候補:
- copy_abilities（pure 3。dm24ex2-cho004 は骨格
  完備だが未解決は「マナゾーンに置いたカードが持つ
  能力をすべて得る」で能力コピーの機構そのもの。
  他2件は text が断片のみで同型でない）
- cost_matching_selection（pure 3。3件とも partial
  に abilities が無く、「捨てたカードと同じコスト」
  等の着地が件ごとに異なる複合）
- effect_negation / negate_effects /
  negate_cannot_attack（効果・能力の無効化系。
  text 断片のみの件を含み機構が揃わない）
- ignore_abilities（pure 3。名前を選んで能力を
  無視する等、件ごとに機構が異なる）
- opponent_choice_branch（pure 3。2件は text が
  断片のみ）
- per_civilization_selection（pure 3。「各文明に
  つき1枚」の複合選択で着地が未検証）
- historic_field / wd_field / dg_field / dm_field
  （フィールド系は別機構）
- joe / j_o_e（J・O・E そのものが別機構）
- shield_event_condition（pure 2。「そのターンに
  自分のシールドが墓地に置かれていた場合」の履歴
  条件。履歴カウンタには shield_left（行き先を
  問わない）しか無く、墓地行きだけの種別も、
  dmx11-027 が要るフィルタつき履歴〔闇のコマンド〕
  も無い＝履歴記録器の拡張が要る新規語彙候補で、
  本弾の最小ではない）
- evolve_from_self_cost_reduce（pure 2。「この
  クリーチャーから進化する」の軽減は発生源を自分に
  固定する読みが未確立）
- power_set（pure 2。mod power_set 自体は第272弾で
  既存だが、対象は同名カードの別刷2件で「パワーが
  0以下の間離れない」等の複合条項も未構築）
- shield_force_filter（pure 2。「シールド・フォース
  能力を持つ」の能力名フィルタが未確立）
- first_turn_attack_trigger（pure 2。「攻撃中、
  相手はクリーチャーを出せない」等も未構築で
  未解決が本 gap に収まらない）
- end_of_turn_bounce_total_cost_play_self
  （pure 2。合計コスト条件の任意数バウンス＋
  手札からの自己出場の複合）

選定根拠: 2件とも partial が骨格完備（text 公式
全文・keywords [s_trigger] 完備）で、未解決は
unsupported の race_declaration 1件（「種族を
ひとつ選ぶ」）だけ。部品はすべて登録済みの確立形:
種族の選択は第136弾の op choose_race {as: kind}
（登録済み dm09-023 / dm09-043 等の呪文でも使用）
で、選んだ種族は filter の races: {race: kind} で
参照する。「好きな数」は select の count: any
（第178879行 notes 等の確立形）、「その数以下」は
束縛した変数の長さ {var: mine} を select の
count 式にし up_to: true を付ける形（登録済み
先例: 「選ぶ数は count 式で参照し up_to で任意に
した」）。破壊は op destroy（parse で move
{to: graveyard, reason: destroy} に正規化）、
手札に戻すは move {to: hand, reason: return}。
rejects 側の partial の notes（「種族の宣言を表す
語彙が無いため unsupported に残した」）は第136弾
以前の古い記録で、語彙は既にある（第455弾と
同じ型）。よって結論は**ドリフト**（追加語彙・
エンジン・defs・スキーマ変更なし）。

形（両件とも spell の op 列）:
[choose_race {as: kind},
 choose {select: {zone: bz, owner: you,
   filter: {types: [creature], races: {race: kind}},
   count: any}, as: mine},
 <破壊 or バウンス> {select: {ref: mine, count: all}},
 choose {select: {zone: bz, owner: opp,
   filter: {types: [creature]},
   count: {var: mine}, up_to: true}, as: theirs},
 <破壊 or バウンス> {select: {ref: theirs, count: all}}]

読みの固定: 「その数」は破壊/バウンスした自分の
クリーチャーの数＝束縛 mine の長さ（{var: mine} は
破壊後に墓地へ移っても束縛時の集合の長さを返す）。
0体選んだ場合は相手側の上限が0になり、相手の
選択判断自体が出ない（select は候補上限0で空を
返す）。相手のクリーチャーを選ぶのは唱えた側
（chooser 既定 you）で、文面どおり。

**補完あり: 両件とも spell のみ**
（text・keywords は partial の時点で公式全文・
完備。partial に spell キー自体が無い）。
alias: dmx08-009 は dm19-028、dmx11-082 は
dm19-052（identity 実測で canon はいずれも対象
自身、aliases_for はこの1件ずつで partial の
source.aliases と一致、rejects に独自行なし）。

**dmx11-082 は real.yaml に手変換済み**（本弾の
照合で判明。real 側の登録形も choose_race
{as: kind} ＋ bounce {count: {var: mine},
up_to: true} の同型で、ドリフト結論の実証に
なっている）。ラウンド330の先例（dmx19-s06:
real.yaml 手変換済みは converted へ二重登録
せず reject 行の除去のみ＝stale 解消。ラウンド
200の Fiona 教訓）どおり、ラウンド490では
dmx08-009 のみ新規登録し、dmx11-082 は
stale 解消（行の除去のみ）とする。本弾の
FORM_B / T1270 は表現可能性の検証用。

proto: T1269（dmx08-009 型）/ T1270（dmx11-082 型）。
判別役は既存 proto を流用: T001 / T1268（種族
テスト）/ T1267（種族アンノウン）/ T872（闇の
マナ役・種族テスト）/ T874（水のマナ役・種族テスト）。

注意: 第455弾の作法で tests.conftest の setup を使う
（DMSIM_SKIP_CONVERTED を立て、proto だけで測る）。
"""
import copy
import os

os.environ.setdefault("DMSIM_SKIP_CONVERTED", "1")

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

NAME_A = "トラップ・コミューン"
TEXT_A = ("S・トリガー(この呪文をシールドゾーンから手札に加える時、"
          "コストを支払わずにすぐ唱えてもよい)\n"
          "種族をひとつ選ぶ。選んだ種族の自分のクリーチャーを、"
          "好きな数破壊する。その後、その数以下の相手の"
          "クリーチャーを選び、破壊する。")
SPELL_A = [
    {"op": "choose_race", "as": "kind"},
    {"op": "choose",
     "select": {"zone": "bz", "owner": "you",
                "filter": {"types": ["creature"],
                           "races": {"race": "kind"}},
                "count": "any"},
     "as": "mine"},
    {"op": "destroy", "select": {"ref": "mine", "count": "all"}},
    {"op": "choose",
     "select": {"zone": "bz", "owner": "opp",
                "filter": {"types": ["creature"]},
                "count": {"var": "mine"}, "up_to": True},
     "as": "theirs"},
    {"op": "destroy", "select": {"ref": "theirs", "count": "all"}},
]
FORM_A = {"id": "dmx08-009", "name": NAME_A,
          "types": ["spell"], "civs": ["darkness"],
          "cost": 4, "mana": 1, "text": TEXT_A,
          "keywords": ["s_trigger"], "spell": SPELL_A}

NAME_B = "ハイドロ・コミューン"
TEXT_B = ("S・トリガー(この呪文をシールドゾーンから手札に加える時、"
          "コストを支払わずにすぐ唱えてもよい)\n"
          "種族をひとつ選ぶ。選んだ種族の自分のクリーチャーを"
          "好きな数、バトルゾーンから自分の手札に戻す。その後、"
          "その数以下の相手のクリーチャーをバトルゾーンから"
          "選び、持ち主の手札に戻す。")
SPELL_B = [
    {"op": "choose_race", "as": "kind"},
    {"op": "choose",
     "select": {"zone": "bz", "owner": "you",
                "filter": {"types": ["creature"],
                           "races": {"race": "kind"}},
                "count": "any"},
     "as": "mine"},
    {"op": "move", "select": {"ref": "mine", "count": "all"},
     "to": "hand", "reason": "return"},
    {"op": "choose",
     "select": {"zone": "bz", "owner": "opp",
                "filter": {"types": ["creature"]},
                "count": {"var": "mine"}, "up_to": True},
     "as": "theirs"},
    {"op": "move", "select": {"ref": "theirs", "count": "all"},
     "to": "hand", "reason": "return"},
]
FORM_B = {"id": "dmx11-082", "name": NAME_B,
          "types": ["spell"], "civs": ["water"],
          "cost": 3, "mana": 1, "text": TEXT_B,
          "keywords": ["s_trigger"], "spell": SPELL_B}

CASES = (("T1269", FORM_A, SPELL_A), ("T1270", FORM_B, SPELL_B))


def _parsed(spell):
    """parse の正規化（destroy → move destroy）を反映した形。"""
    out = []
    for op in spell:
        if op["op"] == "destroy":
            out.append({"op": "move", "select": op["select"],
                        "to": "graveyard", "reason": "destroy"})
        else:
            out.append(op)
    return out


def _rules():
    return load_rules()


def _bz(e, p):
    return sorted(e.cdef(c).id for c in e.bz_tops(p))


def _zone(e, z, p):
    return sorted(e.cdef(c).id for c in e.zlist(z, p))


def _cast(e, defn, race, picks):
    """defn を唱え、種族 race を選び、choose_cards
    判断を picks（{defn: 体数} のリスト）の順に答える。
    choose_cards 判断の回数を返す。"""
    picks = list(picks)
    n_choose = 0
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and any(k.startswith(f"play:{defn}")
                                  for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith(f"play:{defn}"))])
            continue
        if kind == "choose_race":
            e.answer([next(i for i, o in enumerate(d["options"])
                           if o["name"] == race)])
            continue
        if kind == "choose_cards":
            n_choose += 1
            want = picks.pop(0) if picks else {}
            ans, used = [], {}
            for i, o in enumerate(d["options"]):
                for dn, n in want.items():
                    if f":{dn}:" in o["key"] and used.get(dn, 0) < n:
                        ans.append(i)
                        used[dn] = used.get(dn, 0) + 1
            e.answer(ans)
            continue
        if kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "yes_no":
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn >= 2:
            break
    return n_choose


# ---------- parse / validation ----------

def test_pilot456_proto_parse():
    for tid, form, spell in CASES:
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "mana", "text",
                  "keywords", "spell"):
            assert c[k] == form[k], (tid, k)
        d = parse_card(copy.deepcopy(c), TABLES)
        assert d.spell == _parsed(spell), tid


def test_pilot456_form_parse():
    for tid, form, spell in CASES:
        d = parse_card(copy.deepcopy(form), TABLES)
        # destroy は move {to: graveyard, reason: destroy} に
        # 正規化される。それ以外は書かれた形のまま
        assert d.spell == _parsed(spell), tid
        assert d.types == ["spell"] and d.cost == form["cost"]


def test_pilot456_def_errors():
    def bad_a(mutate):
        form = copy.deepcopy(FORM_A)
        mutate(form)
        return form

    cases = [
        # 未知の op
        bad_a(lambda f: f["spell"].__setitem__(
            0, {"op": "declare_race", "as": "kind"})),
        # choose_race に as が無い
        bad_a(lambda f: f["spell"][0].pop("as")),
        # choose に as が無い
        bad_a(lambda f: f["spell"][1].pop("as")),
        # filter の未知キー
        bad_a(lambda f: f["spell"][1]["select"]["filter"].update(
            {"race": "テスト"})),
        # select の未知ゾーン
        bad_a(lambda f: f["spell"][1]["select"].update(
            {"zone": "field"})),
    ]
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- 実挙動: dmx08-009 型（破壊） ----------

def test_a_destroy_chosen_race_and_same_number_of_opponents():
    """本ケース: 種族「テスト」を選び、自分のテスト
    2体を破壊すると、相手のクリーチャーを2体まで
    破壊できる（2体選んで破壊）。選ばなかった自分の
    アンノウンと、残りの相手1体は場に残る。"""
    e = setup(_rules(),
              {"hand": ["T1269"],
               "mana": ["T872", "T001", "T001", "T001"],
               "bz": ["T001", "T001", "T1267"]},
              {"bz": ["T001", "T001", "T1267"],
               "shield": ["T001"] * 5})
    n = _cast(e, "T1269", "テスト", [{"T001": 2},
                                     {"T001": 1, "T1267": 1}])
    assert n == 2                       # 自分側と相手側の2回
    assert _bz(e, 0) == ["T1267"]       # 自分はアンノウンだけ残る
    assert _bz(e, 1) == ["T001"]        # 相手は1体だけ残る
    assert _zone(e, "graveyard", 0) == ["T001", "T001", "T1269"]
    assert _zone(e, "graveyard", 1) == ["T001", "T1267"]


def test_a_zero_chosen_means_no_opponent_choice():
    """判別: 自分のクリーチャーを0体選ぶと「その数」は
    0になり、相手側の選択判断自体が出ず、何も破壊
    されない。"""
    e = setup(_rules(),
              {"hand": ["T1269"],
               "mana": ["T872", "T001", "T001", "T001"],
               "bz": ["T001", "T001", "T1267"]},
              {"bz": ["T001", "T001", "T1267"],
               "shield": ["T001"] * 5})
    n = _cast(e, "T1269", "テスト", [{}, {"T001": 1}])
    assert n == 1                       # 相手側の判断は出ない
    assert _bz(e, 0) == ["T001", "T001", "T1267"]
    assert _bz(e, 1) == ["T001", "T001", "T1267"]
    assert _zone(e, "graveyard", 0) == ["T1269"]
    assert _zone(e, "graveyard", 1) == []


def test_a_other_race_offers_only_matching():
    """判別: 種族「アンノウン」を選ぶと、自分の
    テスト2体は候補に出ず（場に残り）、アンノウン
    1体だけが破壊され、相手は1体までしか破壊
    できない。"""
    e = setup(_rules(),
              {"hand": ["T1269"],
               "mana": ["T872", "T001", "T001", "T001"],
               "bz": ["T001", "T001", "T1267"]},
              {"bz": ["T001", "T001", "T1267"],
               "shield": ["T001"] * 5})
    n = _cast(e, "T1269", "アンノウン", [{"T1267": 1}, {"T001": 1}])
    assert n == 2
    assert _bz(e, 0) == ["T001", "T001"]
    assert _bz(e, 1) == ["T001", "T1267"]
    assert _zone(e, "graveyard", 0) == ["T1267", "T1269"]
    assert _zone(e, "graveyard", 1) == ["T001"]


# ---------- 実挙動: dmx11-082 型（バウンス） ----------

def test_b_bounce_chosen_race_and_same_number_of_opponents():
    """本ケース: 種族「テスト」を選び、自分のテスト
    1体を手札に戻すと、相手のクリーチャーを1体まで
    持ち主の手札に戻せる（アンノウンを選んで戻す）。"""
    e = setup(_rules(),
              {"hand": ["T1270"],
               "mana": ["T874", "T001", "T001"],
               "bz": ["T001", "T1267"]},
              {"bz": ["T001", "T001", "T1267"],
               "shield": ["T001"] * 5})
    n = _cast(e, "T1270", "テスト", [{"T001": 1}, {"T1267": 1}])
    assert n == 2
    assert _bz(e, 0) == ["T1267"]       # 自分はアンノウンだけ残る
    assert "T001" in _zone(e, "hand", 0)  # 戻したテストが手札へ
    assert _bz(e, 1) == ["T001", "T001"]
    assert "T1267" in _zone(e, "hand", 1)  # 相手のアンノウンは持ち主の手札へ
    assert _zone(e, "graveyard", 0) == ["T1270"]


def test_b_zero_chosen_means_no_bounce():
    """判別: 自分のクリーチャーを0体戻すと、相手側の
    選択判断自体が出ず、どちらも何も戻らない。"""
    e = setup(_rules(),
              {"hand": ["T1270"],
               "mana": ["T874", "T001", "T001"],
               "bz": ["T001", "T1267"]},
              {"bz": ["T001", "T001", "T1267"],
               "shield": ["T001"] * 5})
    n = _cast(e, "T1270", "テスト", [{}, {"T001": 1}])
    assert n == 1
    assert _bz(e, 0) == ["T001", "T1267"]
    assert _bz(e, 1) == ["T001", "T001", "T1267"]
    assert "T1267" not in _zone(e, "hand", 1)
