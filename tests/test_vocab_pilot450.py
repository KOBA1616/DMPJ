"""語彙パイロット第450弾: 「このクリーチャーが出た時、
カードを３枚まで引く」（draw_up_to のうち
dm24ex3-rp2dm1 聖霊超王 H・アルカディアス）。

センサス（rejects 1,881件を取り直し）: pure 1,733件
（972家族）/ multi 130件 / 空 gaps 18件。pure の大半は
範囲外（gr_summon 147 / aura 108＝除外確定 /
hyperdimensional_zone 105 / dragheart 45 /
psychic_filter 45 / hyperdimensional_summon 41 /
out_of_game 23 / duelist_link 20 / outside_game 12 /
pandora_shift 4）か評価済み却下（第316〜320・355〜449弾）
・残置群。本弾はここから先の新規領域で、census-first に
選定した。

選定根拠: draw_up_to は pure 2件。在範囲の pure 家族は
すべて4件以下に枯渇している中で、本ファミリーの
dm24ex3-rp2dm1 は partial が骨格完備（abilities 4件
構築済み・text は通常面の公式全文）で、未解決が
「カードを３枚まで引く」1条項だけであり、その形は
登録済みカードに確立形がある:
- dm21-040 アクア・ウォリアー「このクリーチャーが
  破壊された時、カードを２枚まで引く」= trigger の
  effect に repeat {times: 2, body: [may [draw
  {count: 1}]]}（source.notes にも明記）。
- dm22ex1-128（ブレイン・タイフーン面）「カードを
  ３枚まで引く」= repeat {times: 3, body: [may
  [draw {count: 1}]]}。
よって本条項は repeat 3 + may draw のドリフトで
正確に表せる（追加語彙・エンジン・defs・スキーマ
変更なし）。

ファミリーのもう1件 dmr09-v01 神人類 ヨミは本弾では
扱わない（残置。ファミリーは解消しない）: partial の
text が「G・リンク」の断片のみで公式全文の補完が要る
こと、シールド保護の replace が instead: [] の未完成
placeholder であること、中央G・リンクの複合検証が
要ることから、本弾の最小ではない。

対象は dm24ex3-rp2dm1 聖霊超王 H・アルカディアス
（光/水 / コスト6 / パワー6500 / 種族 エンジェル・
コマンド/超化獣、mana 1、超化獣＝hyper: true）。
partial の abilities 4件（ハイパー時パワー+6000
static／ジャストダイバー trigger／ハイパー時
triple_breaker grant static／ハイパー時・自分の
タップしているクリーチャーがあれば相手は呪文を
唱えられない deny static）は構築済みで、本弾は
CIP ドロー trigger をジャストダイバー trigger の
直後（文面の条項順）に挿入するだけ。
**補完あり: abilities（CIP trigger 1件のみ。
text・keywords は partial の時点で公式全文・完備）**。
alias は dm24ex3-rp2dmsec1 / dm24rp2-dm1 /
dm24rp2-secdm1（identity 実測で canon は対象自身、
aliases_for はこの3件、rejects に独自行なし）。

公式境界: 「３枚まで」は0〜3枚の任意であり、1回
断っても残りの回は引き直せる（repeat の各回が独立の
may）。ドローは自分の山札からで、山札が尽きる場合は
引ける分だけ引く（draw の既定動作）。

proto T1242（dm24ex3-rp2dm1 型）。判別役は既存の
T002（山札・手札のフィラー）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    DefError, load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME = "聖霊超王 H・アルカディアス"
TEXT = ("ブロッカー\nジャストダイバー\nW・ブレイカー\n"
        "このクリーチャーが出た時、カードを３枚まで引く。\n"
        "ハイパー化：自分の他のクリーチャーを１体タップする。"
        "（自分のメインステップ中に、ハイパーモードを解放できる。"
        "ハイパーモードは次の自分のターンのはじめまで続く）")

BUILT4 = [
    {"kind": "static", "affects": "self",
     "mod": {"power": 6000}, "if": {"hyper": True}},
    {"kind": "trigger",
     "when": {"event": "move", "to": "bz", "subject": "self"},
     "effect": [{"op": "modify", "select": {"ref": "self"},
                 "mod": {"deny": ["be_chosen", "be_attacked"]},
                 "duration": "until_next_own_turn_start"}]},
    {"kind": "static", "affects": "self",
     "mod": {"grant": ["triple_breaker"]}, "if": {"hyper": True}},
    {"kind": "static",
     "affects": {"zone": "hand", "owner": "opp",
                 "filter": {"types": ["spell"]}},
     "mod": {"deny": ["cast"]},
     "if": {"all": [{"hyper": True},
                    {"exists": {"zone": "bz", "owner": "you",
                                "count": 1,
                                "filter": {"types": ["creature"],
                                           "tapped": True}}}]}},
]

CIP_TRIGGER = {"kind": "trigger",
               "when": {"event": "move", "to": "bz",
                        "subject": "self"},
               "effect": [{"op": "repeat", "times": 3,
                           "body": [{"op": "may",
                                     "body": [{"op": "draw",
                                               "count": 1}]}]}]}

ABILITIES = BUILT4[:2] + [CIP_TRIGGER] + BUILT4[2:]

FORM = {"id": "dm24ex3-rp2dm1", "name": NAME,
        "types": ["creature"], "civs": ["light", "water"],
        "cost": 6, "power": 6500,
        "races": ["エンジェル・コマンド", "超化獣"],
        "mana": 1, "text": TEXT,
        "keywords": ["blocker", "double_breaker"],
        "hyper": True, "abilities": ABILITIES}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot450_proto_parse(rules):
    c = proto_card("T1242")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "hyper", "abilities"):
        assert c[k] == FORM[k], k
    d = rules.cards["T1242"]
    assert d.name == NAME and d.power == 6500
    assert CIP_TRIGGER in d.abilities


def test_pilot450_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert d.name == NAME and d.power == 6500
    assert CIP_TRIGGER in d.abilities


def test_pilot450_def_errors():
    def bad_form(mutate):
        card = copy.deepcopy(FORM)
        mutate(card["abilities"][2])
        return card
    # repeat の times が文字列
    with pytest.raises(DefError):
        parse_card(bad_form(
            lambda t: t["effect"][0].update(times="3")), TABLES)
    # may の body の未知 op
    with pytest.raises(DefError):
        parse_card(bad_form(
            lambda t: t["effect"][0]["body"][0].update(
                body=[{"op": "draww", "count": 1}])), TABLES)
    # draw の count が文字列
    with pytest.raises(DefError):
        parse_card(bad_form(
            lambda t: t["effect"][0]["body"][0]["body"][0].update(
                count="1")), TABLES)
    # when の未知イベント
    with pytest.raises(DefError):
        parse_card(bad_form(
            lambda t: t.update(when={"event": "movee", "to": "bz",
                                     "subject": "self"})), TABLES)


# ---------- 実挙動（出た時ドローの回数制御） ----------

def _run(rules, script):
    """相手ターン中に T1242 を手札からバトルゾーンへ
    注入し（第443弾の ev_task 作法）、CIP ドローの
    yes_no 判断に script の順で答える。自分のターン2の
    charge 判断で止め、(yes_no の提示回数, 引いた枚数)
    を返す。引いた枚数は山札の減りからターン開始ドロー
    1枚を差し引いて数える。"""
    e = scenario.build(rules, {"p0": {"hand": ["T1242"]},
                               "p1": {"hand": ["T002"],
                                      "mana": ["T002", "T002"]},
                               "filler": "T002", "seed": 1,
                               "deck_size": 20})
    src = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T1242")
    deck0 = len(e.zlist("deck", 0))
    answers = list(script)
    injected = False
    yes_no = 0
    for _ in range(300):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        keys = [o.get("key") for o in d["options"]]
        kind = d["kind"]
        if injected and kind == "yes_no" and d.get("player") == 0:
            yes_no += 1
            a = answers.pop(0) if answers else "no"
            e.answer([keys.index(a)])
            continue
        if kind == "block":
            e.answer([keys.index("no_block")])
            continue
        if kind in ("declare_strigger", "declare_sback"):
            e.answer([])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if not injected and kind == "main" and d.get("player") == 1:
            injected = True
            e._push(e.ev_task([{"ev": "move",
                                "subject": e.s.ref(src),
                                "to": "bz", "reason": "summon"}]))
            continue
        if injected and kind == "charge" \
                and d.get("player") == 0 and e.s.turn == 3:
            break
    else:
        raise AssertionError("driver limit reached")
    assert injected
    drawn = deck0 - len(e.zlist("deck", 0)) - 1  # ターン開始ドロー
    return yes_no, drawn


def test_draw_three(rules):
    """3回とも引く: yes_no は3回提示され、3枚引く。"""
    yes_no, drawn = _run(rules, ["yes", "yes", "yes"])
    assert yes_no == 3
    assert drawn == 3


def test_draw_zero(rules):
    """すべて断る: 提示は3回とも出るが、1枚も引かない
    （「まで」＝0枚も選べる）。"""
    yes_no, drawn = _run(rules, ["no", "no", "no"])
    assert yes_no == 3
    assert drawn == 0


def test_draw_one_then_stop(rules):
    """1枚引いて残りを断る: 1枚だけ引く。"""
    yes_no, drawn = _run(rules, ["yes", "no", "no"])
    assert yes_no == 3
    assert drawn == 1


def test_draw_after_decline(rules):
    """1回断っても次の回は引ける: 合計1枚（repeat の
    各回が独立の may であることの判別）。"""
    yes_no, drawn = _run(rules, ["no", "yes", "no"])
    assert yes_no == 3
    assert drawn == 1
