"""語彙パイロット第454弾: gachinko_cost_bonus（pure 2件）。

「ガチンコ・ジャッジ中、自分の見せるカードのコストを
N多くする」という常在型が表せなかった2件:
- dmd07-002 超無双 ヤマタヘッド 8th G: 見せるドラゴン
  すべてのコストを8多くする（対象を絞る形）。
- dmr05-s05 アクア・インテリジェンス 3rd G: 見せる
  カードのコストを3多くする（無条件の形）。

センサス（rejects 1,873件を取り直し）: pure 1,725件
（969家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下のロングテール。第450・451弾で
個別評価して見送った候補（cost_sum_of_revealed /
spell_replay / shield_manipulation / dokindam_gacha /
victory_icon_filter / climax_dorongo / doron_go /
cancel_attack / next_spell_cost_reduction / flying /
dynamic_name_reference_filter / conditional_resummon）
と残置群（dm27-051 の発生源紐づけ、dmr09-v01 の複合）
は覆す根拠が無く再提案しない。本弾で個別に評価して
見送った候補: once_per_turn_graveyard_summon_permission
（pure 2。ゾーンからの召喚許可＋ターン1回の数えが未確立で、
partial はマナ置き時誘発も欠く）、tamaseed_from_mana
（pure 2。マナゾーンからのタマシード実行許可が未確立で、
dmrp21-023 の partial はマッハファイター誘発が重複する
不整合あり）、compare_card_cost_to_count（pure 2。2件とも
「公開カードのコストとマナ枚数の比較」の着地が異なり
同型でない）、master_g_breaker / break_preparation /
cip_trigger_double（pure 2。ブレイカー変種・誘発二重化は
エンジンの基幹機構で最小でない）、after_attack_destroy
（pure 2。代替コスト＋可能なら攻撃＋攻撃後破壊の複合）。

選定根拠: 2件とも同型（攻撃時ガチンコ・ジャッジ誘発は
partial に構築済みで、未解決は「見せるカードのコスト
加算」の常在型1件だけ）。比較点は op_gachinko の
勝敗判定1箇所だけで、特性のコスト自体を変えずに
済むため、追加は mod キー1つで足りる（最小の新規語彙）。

新規語彙は最小の1キー: 常在型 mod **gachinko_cost**。
int 形（見せるカードすべてに +N）と dict 形
{amount, filter?}（filter に合う見せカードだけに +N）。
読み取りは op_gachinko のコスト比較でのみ行い
（by: "power" の比較には効かない）、各プレイヤーの
加算はそのプレイヤー自身のバトルゾーンの常在型から
だけ来る。特性（chars）のコストは変えない。
変更: dmsim/cards/defs.py（MOD_KEYS に追加＋mod 検証）、
dmsim/cards/schema.py（型を追加）＋ card.schema.json
再生成（差分は gachinko_cost のみ）、dmsim/engine/
ops.py（_gachinko_bonus の新設＋op_gachinko の比較で
読む）。新規の状態フィールドは無いため Rust state.rs
ミラーは不要。エンジンを触るため verified_engine の
ハッシュは古くなるが、rust_stamp は第445弾起因で
既に stale（Python のみ動作）で本弾でも再記録しない。

対象（identity 実測でどちらも canon は対象自身、
alias 無し）:
- dmd07-002 超無双 ヤマタヘッド 8th G（火/コスト7/
  パワー12000、進化クリーチャー）。partial は骨格完備
  （text 公式全文、攻撃時誘発構築済み、keywords
  [triple_breaker]）だが evolve_from が無い。
  **補完あり: evolve_from {race_has: ドラゴン}
  （登録済み dm27-007 と同じ「進化-自分のドラゴン」
  の形）＋abilities（static 1件を誘発の後へ追加）**。
- dmr05-s05 アクア・インテリジェンス 3rd G（水/
  コスト7/パワー7000）。partial は骨格完備。
  **補完あり: abilities のみ**（static 1件を誘発の
  後へ追加）。

proto: T1259（dmd07-002 型）/ T1260（dmr05-s05 型）。
判別役: T1261（コスト5のドラゴン）/ T1262（コスト5の
非ドラゴン）/ T1263（コスト7）/ T1264（コスト3）。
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
from dmsim.engine.ops import _gachinko_bonus  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

NAME_A = "超無双 ヤマタヘッド 8th G"
TEXT_A = ("進化-自分のドラゴン１体の上に置く。\n"
          "このクリーチャーが攻撃する時、相手とガチンコ・ジャッジする。"
          "自分が勝ったら、バトルゾーンにある相手のパワー12000以下の"
          "クリーチャーを１体破壊する。(ガチンコ・ジャッジ：各プレイヤーは"
          "自身の山札の上から１枚目を見せ、それを一番下に置く。そのカードの"
          "コストが相手以上であれば、自分の勝ちとする)\n"
          "ガチンコ・ジャッジ中、自分の見せるドラゴンすべてのコストを"
          "８多くする。\n"
          "T・ブレイカー(このクリーチャーはシールドを３枚ブレイクする)")
TRIGGER_A = {"kind": "trigger",
             "when": {"event": "attack", "subject": "self"},
             "effect": [{"op": "gachinko", "times": 1, "as": "wins"},
                        {"op": "if",
                         "cond": {"cmp": [{"var": "wins"}, ">=", 1]},
                         "then": [{"op": "destroy",
                                   "select": {"zone": "bz", "owner": "opp",
                                              "count": 1,
                                              "filter": {"types": ["creature"],
                                                         "power_le": 12000}}}]}]}
STATIC_A = {"kind": "static", "affects": "self",
            "mod": {"gachinko_cost": {"amount": 8,
                                      "filter": {"race_has": "ドラゴン"}}}}
FORM_A = {"id": "dmd07-002", "name": NAME_A,
          "types": ["creature"], "civs": ["fire"],
          "cost": 7, "power": 12000,
          "races": ["レッド・コマンド・ドラゴン", "ハンター", "エイリアン"],
          "mana": 1, "evolve_from": {"race_has": "ドラゴン"},
          "text": TEXT_A, "keywords": ["triple_breaker"],
          "abilities": [TRIGGER_A, STATIC_A]}

NAME_B = "アクア・インテリジェンス 3rd G"
TEXT_B = ("このクリーチャーが攻撃する時、相手とガチンコ・ジャッジする。"
          "自分が勝ったら、バトルゾーンにある相手のコスト６以下の"
          "クリーチャーをすべて、持ち主の手札に戻す。(ガチンコ・ジャッジ："
          "各プレイヤーは自身の山札の上から１枚目を見せ、それを一番下に置く。"
          "そのカードのコストが相手以上であれば、自分の勝ちとする)\n"
          "ガチンコ・ジャッジ中、自分が見せるカードのコストを３多くする。\n"
          "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)")
TRIGGER_B = {"kind": "trigger",
             "when": {"event": "attack", "subject": "self"},
             "effect": [{"op": "gachinko", "times": 1, "as": "wins"},
                        {"op": "if",
                         "cond": {"cmp": [{"var": "wins"}, ">=", 1]},
                         "then": [{"op": "move",
                                   "select": {"zone": "bz", "owner": "opp",
                                              "count": "all",
                                              "filter": {"types": ["creature"],
                                                         "cost_le": 6}},
                                   "to": "hand", "reason": "return"}]}]}
STATIC_B = {"kind": "static", "affects": "self",
            "mod": {"gachinko_cost": 3}}
FORM_B = {"id": "dmr05-s05", "name": NAME_B,
          "types": ["creature"], "civs": ["water"],
          "cost": 7, "power": 7000,
          "races": ["リキッド・ピープル", "ハンター"],
          "mana": 1,
          "text": TEXT_B, "keywords": ["double_breaker"],
          "abilities": [TRIGGER_B, STATIC_B]}


def _rules():
    return load_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.zlist("bz", p)
            if e.s.cards[c].controller == p and e.s.cards[c].top_of < 0]


def _drive(e, attack, max_steps=500):
    """ターン1に attack（defn）をプレイヤー攻撃させ、残りの
    判断は既定の答え方（ブロックしない・選択は先頭）で流す。"""
    state = {"attacked": False}
    for _ in range(max_steps):
        if e.s.turn > 1:
            break
        d = e.advance()
        if d is None:
            break
        if e.s.turn > 1:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and not state["attacked"]:
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{attack}:player"]
            if hit:
                state["attacked"] = True
                e.answer([hit[0]])
                continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert state["attacked"]
    return e


# ---------- parse / validation ----------

def test_pilot454_proto_parse():
    for tid, form in (("T1259", FORM_A), ("T1260", FORM_B)):
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            assert c[k] == form[k], (tid, k)
    assert proto_card("T1259")["evolve_from"] == FORM_A["evolve_from"]
    for tid in ("T1261", "T1262", "T1263", "T1264"):
        parse_card(proto_card(tid), TABLES)


def test_pilot454_form_raw_parse():
    # parse は destroy を move（to: graveyard, reason: destroy）へ
    # 正規化する。static はそのまま残る
    for form, static in ((FORM_A, STATIC_A), (FORM_B, STATIC_B)):
        d = parse_card(copy.deepcopy(form), TABLES)
        assert static in d.abilities
        trig = next(ab for ab in d.abilities if ab["kind"] == "trigger")
        assert trig["when"] == {"event": "attack", "subject": "self"}
        assert trig["effect"][0] == {"op": "gachinko", "times": 1,
                                     "as": "wins"}
        assert trig["effect"][1]["op"] == "if"


def test_pilot454_def_errors():
    def bad(value):
        form = copy.deepcopy(FORM_B)
        form["abilities"][1]["mod"] = {"gachinko_cost": value}
        return form

    for value in ("3", -1, True, {"filter": {"types": ["creature"]}},
                  {"amount": "3"}, {"amount": 3, "extra": 1},
                  {"amount": 3, "filter": {"unknown_key": 1}}):
        with pytest.raises(DefError):
            parse_card(bad(value), TABLES)


# ---------- 特性レベル（加算は chars に漏れない） ----------

def test_bonus_reads_and_chars_unchanged():
    e = setup(_rules(), {"bz": ["T1260"], "deck": ["T002", "T1261"]},
              {"deck": ["T002"]})
    dragon = next(c for c in e.zlist("deck", 0)
                  if e.s.cards[c].defn == "T1261")
    # int 形: 見せるカードすべてに +3
    assert _gachinko_bonus(e, 0, dragon) == 3
    # 相手側には発生源が無い
    assert _gachinko_bonus(e, 1, dragon) == 0
    # 特性のコスト自体は変わらない（ジャッジの比較でのみ効く）
    assert e.chars_ro(dragon)["cost"] == 5
    src = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1260")
    assert e.chars_ro(src)["cost"] == 7


def test_bonus_filter_discriminates():
    e = setup(_rules(), {"bz": ["T1259"],
                         "deck": ["T002", "T1261", "T1262"]},
              {"deck": ["T002"]})
    dragon = next(c for c in e.zlist("deck", 0)
                  if e.s.cards[c].defn == "T1261")
    beast = next(c for c in e.zlist("deck", 0)
                 if e.s.cards[c].defn == "T1262")
    # dict 形: ドラゴンだけ +8、非ドラゴンは 0
    assert _gachinko_bonus(e, 0, dragon) == 8
    assert _gachinko_bonus(e, 0, beast) == 0


# ---------- 実挙動 ----------

def test_a_win_destroys_with_dragon_bonus():
    """本ケース（dict 形）: 見せるドラゴン（コスト5）に
    +8 が乗り、相手のコスト7に勝って破壊する。加算が
    無ければ 5 < 7 で負け。"""
    e = setup(_rules(), {"bz": ["T1259"], "deck": ["T002", "T1261"]},
              {"bz": ["T1262"], "deck": ["T002", "T1263"]})
    _drive(e, "T1259")
    assert "T1262" in _defns(e, "graveyard", 1)   # 勝って破壊
    assert "T1262" not in _bz(e, 1)
    # 見せたカードは両方とも山札の一番下へ
    assert _defns(e, "deck", 1)[-1] == "T1263"
    assert "T1261" in _defns(e, "deck", 0)


def test_a_lose_with_non_dragon_reveal():
    """判別: 見せるのが非ドラゴン（コスト5）なら加算は
    乗らず、相手のコスト7に負けて破壊は起きない。"""
    e = setup(_rules(), {"bz": ["T1259"], "deck": ["T002", "T1262"]},
              {"bz": ["T1264"], "deck": ["T002", "T1263"]})
    _drive(e, "T1259")
    assert "T1264" in _bz(e, 1)                   # 破壊されない
    assert "T1264" not in _defns(e, "graveyard", 1)


def test_b_win_bounces_only_cost_le_6():
    """本ケース（int 形）: 見せるコスト5に +3 が乗り、
    相手のコスト7に勝って、コスト6以下の相手クリーチャー
    だけが手札に戻る。"""
    e = setup(_rules(), {"bz": ["T1260"], "deck": ["T002", "T1261"]},
              {"bz": ["T1262", "T1263"], "deck": ["T002", "T1263"]})
    _drive(e, "T1260")
    assert "T1262" in _defns(e, "hand", 1)        # コスト5は戻る
    assert "T1262" not in _bz(e, 1)
    assert "T1263" in _bz(e, 1)                   # コスト7は残る


def test_b_lose_no_bounce():
    """判別: 見せるコスト3に +3 しても相手のコスト7には
    届かず（6 < 7）、バウンスは起きない。"""
    e = setup(_rules(), {"bz": ["T1260"], "deck": ["T002", "T1264"]},
              {"bz": ["T1262"], "deck": ["T002", "T1263"]})
    _drive(e, "T1260")
    assert "T1262" in _bz(e, 1)
    assert "T1262" not in _defns(e, "hand", 1)


def test_opponent_bonus_applies_to_opponent_reveal():
    """判別: 相手の場の加算は相手の見せるカードに乗る。
    自分の見せる非ドラゴン（コスト5、加算なし）に対し、
    相手の見せるコスト3に相手の +3 が乗って 6 になり、
    自分は負ける（相手の加算が無ければ 5 >= 3 で勝ち、
    相手の T1262 が破壊されていた）。"""
    e = setup(_rules(), {"bz": ["T1259"], "deck": ["T002", "T1262"]},
              {"bz": ["T1260", "T1262"], "deck": ["T002", "T1264"]})
    _drive(e, "T1259")
    assert "T1262" in _bz(e, 1)                   # 破壊されない＝負け
    assert "T1262" not in _defns(e, "graveyard", 1)
