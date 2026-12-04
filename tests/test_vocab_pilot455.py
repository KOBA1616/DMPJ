"""語彙パイロット第455弾: first_time_tap（pure 2件全件）。

「各ターン、このクリーチャーがはじめてタップした時、〜」
が表せないとして残っていた2件:
- dmr06-015 偽りの名 シデン・ラゴン: はじめてタップ
  した時、山札の上1枚を全プレイヤーに見せ、それが
  アンノウンなら手札に加え、このクリーチャーを
  アンタップしてもよい。
- dmr08-017 真実の名 ニドギリ・ラゴン: はじめて
  タップした時、アンタップする。

センサス（rejects 1,871件を取り直し）: pure 1,723件
（968家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下のロングテール。第450・
451・454弾で個別評価して見送った候補（cost_sum_of_
revealed / spell_replay / shield_manipulation /
dokindam_gacha / victory_icon_filter / climax_
dorongo / doron_go / cancel_attack / next_spell_
cost_reduction / flying / dynamic_name_reference_
filter / conditional_resummon / once_per_turn_
graveyard_summon_permission / tamaseed_from_mana /
compare_card_cost_to_count / master_g_breaker /
break_preparation / cip_trigger_double /
after_attack_destroy / ignore_cannot_attack_
abilities）と残置群（dm27-051 の発生源紐づけ、
dmr09-v01 の複合）は覆す根拠が無く再提案しない。
本弾で個別に評価して見送った候補:
- opponent_creature_entry_limit_two_per_turn
  （pure 2。条項自体は第452弾 enter_limit {count: 2}
  のドリフトで表せるが、両行とも partial が無く
  （未試行の raw 行）、ジャストダイバーの誘発形や
  「各ターンに1度」の種族出場誘発まで未構築で、
  骨格完備でない。次点として残す）
- attack_chance（pure 3。文面は全件スマッシュ・
  バーストで gap 名とずれ、自分の呪文面を場に
  置いたまま唱える別機構。partial は faces のみ）
- all_civs_treatment（pure 3。常在型の扱い／
  G-NEO 進化許可／スペース・チャージ起動と機構が
  揃わず、partial に abilities が無い）
- exclude_ref（pure 3。2件は partial が無く、
  アバレチェーン2件＋クロスギアで同型でない）
- power_comparison（pure 3。パワー比較の着地が
  件ごとに異なり同型でない）
- opponent_random_choice / opponent_reveal_choice
  （各 pure 3。伏せた手札を相手が選ぶ機構が未確立
  で、他の条項も揃わない）
- majibomber（pure 3。マジボンバー自体が
  「上N枚を見る＋見たカードと手札からの複合選択」
  の新機構で、残りの条項も件ごとに異なる）
- broken_shields_no_s_trigger（pure 2。ブレイク
  したシールドへの発生源紐づけで、残置中の
  dm27-051 と同じ機構＝置換の発生源走査の
  専用ステージ待ち）

選定根拠: 2件とも partial が骨格完備（text 公式
全文・keywords 完備）で、未解決は本 gap の条項
1件だけ。その条項「各ターン、はじめてタップした
時」は第2弾で導入され第105弾で tap イベントに
適用された確立形 trigger {first_time: true,
when: {event: tap, subject: self}} そのもので、
登録済みにも同形がある（dm24rp1-043 / dmc67-001
は first_time＋tap＋subject: self＋untap self で
本弾の dmr08-017 と同一文面）。rejects 側の
gap 名（first_time_tap）と partial の notes
（「ターン内初タップの照合を表す語彙が無い」）は
第105弾以前の古い記録で、語彙は既にある。よって
結論は**ドリフト**（追加語彙・エンジン・defs・
スキーマ変更なし）。

形:
- dmr08-017（proto T1265）: trigger {first_time:
  true, when: {event: tap, subject: self},
  effect: [untap {select: {ref: self}}]}
  （第105弾の形そのまま）。
- dmr06-015（proto T1266）: trigger {first_time:
  true, when: {event: tap, subject: self},
  effect: [choose {select: {zone: deck, owner:
  you, from_top: 1, count: 1}, as: top,
  reveal: true},
  if {exists: {ref: top, filter: {race_has:
  アンノウン}}} then: [move {select: {ref: top},
  to: hand, reason: draw}, may [untap
  {select: {ref: self}}]]]}
  （「すべてのプレイヤーに見せる」= choose の
  reveal: true。「見せたカードが〜なら」の分岐は
  登録済み dmc67-006 の choose＋if＋exists
  {ref, filter} の形。手札に加える move の
  reason: draw は登録済み dmr05-003 等の形。
  アンタップだけが「してもよい」＝ may は
  untap のみを包む）。

first_time の読み（第2弾・第105弾の確立形）:
ゲートは「その出来事がこのターン最初に起きた時
だけ」で、同名・同能力で共有する（最初の出来事
では全コピーが誘発する）。ターンが変われば
また効く（turn_counters はターンごとに落ちる）。

**補完あり: 両件とも abilities のみ**
（text・keywords は partial の時点で公式全文・
完備）。alias はどちらも無し（identity 実測で
canon は対象自身、aliases_for は空）。

proto: T1265（dmr08-017 型）/ T1266（dmr06-015 型）。
判別役: T1267（アンノウン）/ T1268（非アンノウン）。
山札の指定リストは末尾が山札の上（第223弾の作法）。

注意: 第223弾の作法で tests.conftest の setup を使う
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

NAME_A = "偽りの名 シデン・ラゴン"
TEXT_A = ("各ターン、このクリーチャーがはじめてタップした時、"
          "自分の山札の上から１枚目をすべてのプレイヤーに見せる。"
          "そのカードがアンノウンであれば手札に加え、"
          "このクリーチャーをアンタップしてもよい。\n"
          "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)")
TRIGGER_A = {"kind": "trigger", "first_time": True,
             "when": {"event": "tap", "subject": "self"},
             "effect": [
                 {"op": "choose",
                  "select": {"zone": "deck", "owner": "you",
                             "from_top": 1, "count": 1},
                  "as": "top", "reveal": True},
                 {"op": "if",
                  "cond": {"exists": {"ref": "top",
                                      "filter": {"race_has": "アンノウン"}}},
                  "then": [
                      {"op": "move", "select": {"ref": "top"},
                       "to": "hand", "reason": "draw"},
                      {"op": "may",
                       "body": [{"op": "untap",
                                 "select": {"ref": "self"}}]}]}]}
FORM_A = {"id": "dmr06-015", "name": NAME_A,
          "types": ["creature"], "civs": ["fire"],
          "cost": 7, "power": 7000,
          "races": ["アーマード・ドラゴン", "アンノウン"],
          "mana": 1, "text": TEXT_A,
          "keywords": ["double_breaker"],
          "abilities": [TRIGGER_A]}

NAME_B = "真実の名 ニドギリ・ラゴン"
TEXT_B = ("ガードマン(自分の他のクリーチャーが攻撃される時、"
          "このクリーチャーをタップしてもよい。そうした場合、"
          "攻撃クリーチャーはかわりにこのクリーチャーを攻撃する)\n"
          "各ターン、このクリーチャーがはじめてタップした時、"
          "アンタップする。\n"
          "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)")
TRIGGER_B = {"kind": "trigger", "first_time": True,
             "when": {"event": "tap", "subject": "self"},
             "effect": [{"op": "untap", "select": {"ref": "self"}}]}
FORM_B = {"id": "dmr08-017", "name": NAME_B,
          "types": ["creature"], "civs": ["fire"],
          "cost": 7, "power": 7000,
          "races": ["アーマード・ドラゴン", "アンノウン"],
          "mana": 1, "text": TEXT_B,
          "keywords": ["guardman", "double_breaker"],
          "abilities": [TRIGGER_B]}


def _rules():
    return load_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _card(e, p, defn):
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].top_of < 0)


def _answer_default(e, d, yes_no):
    """既定の答え方: ブロックしない・マナは最小・
    選択は先頭から最小枚数・yes_no は yes_no リスト
    から順に消費（尽きたら no）。"""
    kind = d["kind"]
    keys = [o["key"] for o in d["options"]]
    if kind == "yes_no":
        a = yes_no.pop(0) if yes_no else "no"
        e.answer([keys.index(a)])
    elif kind == "block":
        e.answer([keys.index("no_block")])
    elif kind in ("pay_mana", "choose_shields"):
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _attack_and_settle(e, defn, yes_no, max_steps=500, turn_limit=1):
    """defn でプレイヤー攻撃し、次の自分の判断
    （攻撃判断の再提示）か相手ターン開始まで進める。
    (yes_no の提示回数) を返す。"""
    seen = {"yes_no": 0, "attacked": False}
    for _ in range(max_steps):
        d = e.advance()
        if d is None or e.s.turn > turn_limit:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack":
            if seen["attacked"]:
                break    # 攻撃が片付いて次の攻撃判断に戻った
                         # （この判断は答えずに残し、次の呼び出しが使う）
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{defn}:player"]
            if hit:
                seen["attacked"] = True
                e.answer([hit[0]])
                continue
        if kind == "yes_no":
            seen["yes_no"] += 1
        _answer_default(e, d, yes_no)
    assert seen["attacked"]
    return seen["yes_no"]


# ---------- parse / validation ----------

def test_pilot455_proto_parse():
    for tid, form in (("T1265", FORM_B), ("T1266", FORM_A)):
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            assert c[k] == form[k], (tid, k)
    for tid in ("T1267", "T1268"):
        parse_card(proto_card(tid), TABLES)


def test_pilot455_form_parse():
    for form, trigger in ((FORM_A, TRIGGER_A), (FORM_B, TRIGGER_B)):
        d = parse_card(copy.deepcopy(form), TABLES)
        # keywords は parse で static に展開される。trigger は1件だけ
        trigs = [ab for ab in d.abilities if ab["kind"] == "trigger"]
        assert len(trigs) == 1
        ab = trigs[0]
        assert ab["first_time"] is True
        assert ab["when"] == {"event": "tap", "subject": "self"}
        assert ab["effect"] == trigger["effect"]


def test_pilot455_def_errors():
    def bad_a(mutate):
        form = copy.deepcopy(FORM_A)
        mutate(form)
        return form

    cases = [
        # when の未知イベント
        bad_a(lambda f: f["abilities"][0]["when"].update(
            {"event": "first_tap"})),
        # effect の未知 op
        bad_a(lambda f: f["abilities"][0]["effect"].__setitem__(
            0, {"op": "peek_top", "as": "top"})),
        # choose に as が無い
        bad_a(lambda f: f["abilities"][0]["effect"][0].pop("as")),
        # trigger の未知キー（first_time の綴り違い）
        bad_a(lambda f: f["abilities"][0].update(
            {"frist_time": True})),
    ]
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- 実挙動: dmr08-017 型（はじめてタップ→アンタップ） ----------

def test_b_first_tap_untaps_second_tap_stays():
    """本ケース: 1回目の攻撃（タップ）では誘発して
    アンタップし、同じターンにもう一度攻撃できる。
    2回目のタップでは誘発せず（first_time ゲート）、
    タップしたままになる。"""
    e = setup(_rules(), {"bz": ["T1265"]}, {"shield": ["T001"] * 5})
    src = _card(e, 0, "T1265")
    _attack_and_settle(e, "T1265", [])
    assert not e.s.cards[src].tapped      # 1回目: 誘発してアンタップ
    # 2回目の攻撃: タップしても今度は誘発しない
    _attack_and_settle(e, "T1265", [])
    assert e.s.cards[src].tapped          # 2回目: タップしたまま


def test_b_gate_resets_next_turn():
    """判別: ターンが変われば first_time ゲートは
    落ちて、また最初のタップで誘発する。"""
    e = setup(_rules(), {"bz": ["T1265"]}, {"shield": ["T001"] * 5})
    src = _card(e, 0, "T1265")
    _attack_and_settle(e, "T1265", [])    # ターン1: 誘発してアンタップ
    assert not e.s.cards[src].tapped
    _attack_and_settle(e, "T1265", [])    # ターン1: 2回目は誘発しない
    assert e.s.cards[src].tapped
    # 相手ターンを流して自分のターン3へ
    for _ in range(500):
        if e.s.turn >= 3 and e.s.active == 0:
            break
        d = e.advance()
        if d is None:
            break
        _answer_default(e, d, [])
    assert e.s.turn >= 3
    assert not e.s.cards[src].tapped      # ターン開始に通常アンタップ
    _attack_and_settle(e, "T1265", [], turn_limit=3)  # ターン3の最初のタップ
    assert not e.s.cards[src].tapped      # また誘発してアンタップ


# ---------- 実挙動: dmr06-015 型（見せる→アンノウンなら手札＋任意アンタップ） ----------

def test_a_unknown_goes_to_hand_and_may_untap_yes():
    """本ケース: 山札の上がアンノウン（T1267）なら
    手札に加わり、「アンタップしてもよい」に yes と
    答えるとアンタップする。"""
    e = setup(_rules(), {"bz": ["T1266"], "deck": ["T002", "T1267"]},
              {"shield": ["T001"] * 5})
    src = _card(e, 0, "T1266")
    yes_no = _attack_and_settle(e, "T1266", ["yes"])
    assert yes_no == 1                     # may は1回だけ提示される
    assert "T1267" in _defns(e, "hand", 0)  # 見せたカードが手札へ
    assert "T1267" not in _defns(e, "deck", 0)
    assert not e.s.cards[src].tapped      # アンタップした


def test_a_unknown_goes_to_hand_and_may_untap_no():
    """判別: アンタップを断っても、手札に加える方は
    任意でないので実行される（may は untap だけを
    包む）。"""
    e = setup(_rules(), {"bz": ["T1266"], "deck": ["T002", "T1267"]},
              {"shield": ["T001"] * 5})
    src = _card(e, 0, "T1266")
    yes_no = _attack_and_settle(e, "T1266", ["no"])
    assert yes_no == 1
    assert "T1267" in _defns(e, "hand", 0)  # 手札には加わる
    assert e.s.cards[src].tapped          # アンタップはしない


def test_a_non_unknown_stays_on_top():
    """判別: 山札の上がアンノウンでなければ、見せる
    だけで何も起きない（手札に加わらず、may 自体が
    提示されず、タップしたまま）。"""
    e = setup(_rules(), {"bz": ["T1266"], "deck": ["T002", "T1268"]},
              {"shield": ["T001"] * 5})
    src = _card(e, 0, "T1266")
    hand0 = len(e.zlist("hand", 0))
    deck0 = _defns(e, "deck", 0)
    yes_no = _attack_and_settle(e, "T1266", ["yes"])
    assert yes_no == 0                     # may は提示されない
    assert _defns(e, "deck", 0) == deck0   # 上のカードはそのまま
    assert _defns(e, "deck", 0)[0] == "T1268"  # zlist は上が先頭
    assert len(e.zlist("hand", 0)) == hand0
    assert e.s.cards[src].tapped          # アンタップしない


def test_a_second_tap_no_trigger():
    """判別: 同じターンの2回目のタップでは誘発
    しない（見せること自体が起きない）。1回目に
    アンノウンを手札に加えてアンタップし、もう一度
    攻撃しても、山札の上の2枚目は動かない。"""
    e = setup(_rules(),
              {"bz": ["T1266"], "deck": ["T002", "T1267", "T1267"]},
              {"shield": ["T001"] * 5})
    src = _card(e, 0, "T1266")
    _attack_and_settle(e, "T1266", ["yes"])
    assert not e.s.cards[src].tapped
    hand1 = len(e.zlist("hand", 0))
    yes_no = _attack_and_settle(e, "T1266", ["yes"])
    assert yes_no == 0                     # 2回目は may も出ない
    assert len(e.zlist("hand", 0)) == hand1  # 2枚目は手札に来ない
    assert _defns(e, "deck", 0)[0] == "T1267"  # 山札の上に残る
    assert e.s.cards[src].tapped          # タップしたまま
