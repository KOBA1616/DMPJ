"""語彙パイロット第460弾: entry_leave_protection
（pure 2件全件）。

「このクリーチャーは、出たターン（召喚された
ターン）、離れない」が表せないとして残っていた
2件:
- dmrp19-013 青守銀 ヘイサン: S・トリガー／
  ブロッカー持ちで、未解決は「このクリーチャー
  は、出たターン、離れない」1条項だけ
  （partial は骨格完備、abilities 未構築）。
- dmex19-m8 鬼ヶ覇王 ジャオウガ: 鬼タイムの
  コスト軽減 static と出た時の全体破壊 trigger は
  partial で構築済みで、未解決は「このクリーチャー
  は、召喚されたターン、離れない」1条項だけ。
  partial の notes が明記するとおり、出た時誘発に
  よる付与では自身の全体破壊との解決順で結果が
  変わるため、常在型でなければならない。

センサス（rejects 1,861件を取り直し）: pure
1,713件（963家族）/ multi 130件 / 空 gaps 18件。
在範囲の pure 家族はすべて4件以下のロング
テール。第450〜459弾で個別評価して見送った
候補と残置群（dm27-051 の発生源紐づけ、
dmr09-v01 の複合、broken_shields_no_s_trigger
＝発生源紐づけ系）は覆す根拠が無く再提案しない。

結論は**ドリフト**（追加語彙・エンジン・defs・
スキーマ変更なし）。形は static 1件:
- static {affects: self, if: {exists: {ref: self,
  filter: {entered_this_turn: true}}},
  mod: {no_leave: true}}

根拠（すべて登録済みの確立部品）:
- 条件 if {exists: {ref: self, filter: {...}}} は
  登録済み dmx02-027（第439弾で再確認された
  「タップしている時」の static の if）の形
  そのもの。フィルタの entered_this_turn は
  第134弾の確立フィルタ（c.entered_turn ==
  そのターン）。
- mod {no_leave: true} は第49弾の確立 mod
  （第457弾の no_leave {by_opp_spell: true} の
  無条件版）。「離れない」に例外の文言は無い
  ため true（例外なし）で、自分の効果でも
  バトル敗北でも離れない。
- 「召喚されたターン」（ジャオウガ）も
  entered_turn の一様な扱いに従う: エンジンに
  召喚／効果による出場の区別は無く、召喚酔い
  （506.1a）も同じ entered_turn で判定される。

補完:
- dmrp19-013 は **abilities のみ**（static 1件。
  text・keywords は partial の時点で公式全文・
  完備）。
- dmex19-m8 は **abilities のみ**（partial の
  2件の間に static を挿入し、書かれた形で
  abilities 3件: 鬼タイム static → 離脱保護
  static → 全体破壊 trigger。text・keywords は
  完備）。

identity 実測: canon はいずれも対象自身。
dmrp19-013 は aliases_for = []、dmex19-m8 は
[dmrp13-km2, promoy19-005]（partial の
source.aliases と一致、rejects に独自行なし）。
rule_convert.split は両件とも定型所有は
キーワードのみ＝ツール側ブロッカーなし。
対象・alias とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
照合済み。第456弾の教訓）。

proto: T1277（dmrp19-013 型）/ T1278
（dmex19-m8 型）。判別役は既存 proto を流用:
T001（バニラ＝巻き込み役）/ T551（火マナ役）/
T620（自分の単体破壊呪文、パワー4000以下）/
T872（闇マナ役）/ T256（相手の無制限破壊呪文）。

注意: 第455弾の作法で tests.conftest の setup を
使う（DMSIM_SKIP_CONVERTED を立て、proto
だけで測る）。
"""
import copy
import os

os.environ.setdefault("DMSIM_SKIP_CONVERTED", "1")

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

STATIC = {"kind": "static", "affects": "self",
          "if": {"exists": {"ref": "self",
                            "filter": {"entered_this_turn": True}}},
          "mod": {"no_leave": True}}

NAME_A = "青守銀 ヘイサン"
TEXT_A = ("S・トリガー（このクリーチャーをシールドゾーンから"
          "手札に加える時、コストを支払わずにすぐ召喚してもよい）\n"
          "ブロッカー（このクリーチャーをタップして、相手"
          "クリーチャーの攻撃先をこのクリーチャーに変更してもよい）\n"
          "このクリーチャーは、出たターン、離れない。")
FORM_A = {"name": NAME_A, "types": ["creature"],
          "civs": ["light"], "cost": 5, "power": 3500,
          "races": ["メタリカ", "レクスターズ"], "mana": 1,
          "text": TEXT_A, "keywords": ["s_trigger", "blocker"],
          "abilities": [STATIC]}

ONI_STATIC = {
    "kind": "static", "affects": "self", "zone": "hand",
    "if": {"cmp": [{"sum": [{"count": {"zone": "shield",
                                       "owner": "you"}},
                            {"count": {"zone": "shield",
                                       "owner": "opp"}}]},
                   "<=", 6]},
    "mod": {"cost": -5}}
CIP_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [{"op": "destroy",
                "select": {"zone": "bz", "owner": "any",
                           "filter": {"types": ["creature"]},
                           "count": "all"}}]}
NAME_B = "鬼ヶ覇王 ジャオウガ"
TEXT_B = ("鬼タイム ：自分と相手のシールドの数が合計６つ以下なら、"
          "このクリーチャーの召喚コストを５少なくする。\n"
          "スピードアタッカー\nT・ブレイカー\n"
          "このクリーチャーは、召喚されたターン、離れない。\n"
          "このクリーチャーが出た時、クリーチャーをすべて破壊する。")
FORM_B = {"name": NAME_B, "types": ["creature"],
          "civs": ["darkness", "fire"], "cost": 10,
          "power": 17000, "races": ["デモニオ", "鬼札王国"],
          "mana": 1, "text": TEXT_B,
          "keywords": ["speed_attacker", "triple_breaker"],
          "abilities": [ONI_STATIC, STATIC, CIP_TRIGGER]}

CASES = (("T1277", FORM_A), ("T1278", FORM_B))

MANA_B = ["T872"] * 5 + ["T551"] * 5   # 闇5＋火5（コスト10）


def _rules():
    return load_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, p, defn):
    # bz は共有ゾーンなのでコントローラーまで見て引く
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].controller == p)


def _answer_default(e, d):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "block":
        e.answer([keys.index("no_block")])
    elif d["kind"] in ("declare_strigger", "declare_sback"):
        e.answer([])
    elif d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "yes_no":
        e.answer([keys.index("no")] if "no" in keys else [0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _drive_until(e, pred, limit=600):
    for _ in range(limit):
        if pred(e):
            return
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        _answer_default(e, d)
    raise AssertionError("drive limit reached")


def _play(e, player, defn):
    """手札から defn を出し、解決が終わって次の
    ターンが始まるまで進める。"""
    turn0 = e.s.turn
    played = False
    for _ in range(600):
        if played and e.s.turn != turn0:
            return
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" \
                and d.get("player") == player \
                and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
            played = True
            continue
        _answer_default(e, d)
    raise AssertionError("play did not finish")


def _cast(e, caster, spell, target_defn, max_steps=300):
    """spell を唱えて target を選び、解決が終わる
    （呪文が唱えた側の墓地に落ちる）まで進める
    （第457弾の作法）。"""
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
        _answer_default(e, d)


# ---------- parse / validation ----------

def test_pilot460_proto_parse():
    for tid, form in CASES:
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            assert c[k] == form[k], (tid, k)
        parse_card(copy.deepcopy(c), TABLES)


def test_pilot460_form_parse():
    for tid, form in CASES:
        d = parse_card(copy.deepcopy({"id": "dmx-x", **form}),
                       TABLES)
        statics = [ab for ab in d.abilities
                   if ab["kind"] == "static"
                   and "no_leave" in ab.get("mod", {})]
        # 書かれた離脱保護 static は parse 後も if つきで
        # 1件ちょうど残る（キーワード展開の static とは別）
        assert len(statics) == 1
        assert statics[0]["affects"] == "self"
        assert statics[0]["if"] == {
            "exists": {"ref": "self",
                       "filter": {"entered_this_turn": True}}}
        assert statics[0]["mod"] == {"no_leave": True}
    db = parse_card(copy.deepcopy({"id": "dmx-x", **FORM_B}),
                    TABLES)
    # 全体破壊 trigger は move {reason: destroy} に
    # 正規化されて残る
    trigs = [ab for ab in db.abilities if ab["kind"] == "trigger"]
    assert len(trigs) == 1
    assert trigs[0]["effect"][0]["reason"] == "destroy"
    assert db.keywords == ["speed_attacker", "triple_breaker"]


def test_pilot460_def_errors():
    def bad(mutate):
        form = {"id": "dmx-x", **copy.deepcopy(FORM_A)}
        mutate(form)
        return form

    cases = [
        # no_leave の未知キー
        bad(lambda f: f["abilities"][0]["mod"].update(
            {"no_leave": {"except_destroyy": True}})),
        # exists の filter の未知キー
        bad(lambda f: f["abilities"][0]["if"]["exists"]
            ["filter"].update({"entered_this_turnn": True})),
        # exists でなく未知の条件キー
        bad(lambda f: f["abilities"][0].update(
            {"if": {"existss": {"ref": "self"}}})),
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


# ---------- 実挙動: dmrp19-013 型（T1277） ----------

def test_a_own_destroy_spell_does_not_remove_on_entry_turn():
    """本ケース＋読みの判別: 出たターンなら、例外の
    無い no_leave: true なので自分の破壊呪文
    （T620）でも離れない。no_leave
    {by_opp_spell: true} の読みなら自分の呪文は
    通ってしまうため、この形と判別できる。"""
    e = setup(_rules(), {"bz": ["T1277"], "hand": ["T620"],
                         "mana": ["T551"] * 3}, {})
    cid = _cid(e, 0, "T1277")
    e.s.cards[cid].entered_turn = e.s.turn   # 出たターンにする
    _cast(e, 0, "T620", "T1277")
    _settle(e)
    assert "T1277" in _defns(e, "bz", 0)
    assert "T1277" not in _defns(e, "graveyard", 0)


def test_a_destroy_spell_removes_after_entry_turn():
    """判別: 出たターンでなければ（entered_turn が
    過去）同じ破壊呪文で離れる。条件
    entered_this_turn の on/off の判別。"""
    e = setup(_rules(), {"bz": ["T1277"], "hand": ["T620"],
                         "mana": ["T551"] * 3}, {})
    # setup の entered_turn=0 はターン1より前＝出た
    # ターンではない。そのまま唱える
    _cast(e, 0, "T620", "T1277")
    _settle(e)
    assert "T1277" in _defns(e, "graveyard", 0)
    assert "T1277" not in _defns(e, "bz", 0)


# ---------- 実挙動: dmex19-m8 型（T1278） ----------

def _jaouga_setup():
    return setup(_rules(),
                 {"hand": ["T1278"], "mana": list(MANA_B),
                  "bz": ["T001"]},
                 {"bz": ["T001"]})


def test_b_cip_destroy_all_spares_self():
    """本ケース: 出た時の全体破壊は、出たターン
    離脱保護（常在型）により自身だけが残り、
    以前からいた両軍のクリーチャーは破壊される。
    出た時誘発による付与形では解決順で自身も
    破壊されてしまうため、常在型との判別になる
    （partial の notes の要求どおり）。"""
    e = _jaouga_setup()
    _play(e, 0, "T1278")
    _drive_until(e, lambda e: e.s.turn >= 2)
    assert "T1278" in _defns(e, "bz", 0)
    assert "T001" not in _defns(e, "bz", 0)
    assert "T001" not in _defns(e, "bz", 1)
    assert "T001" in _defns(e, "graveyard", 0)
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1278" not in _defns(e, "graveyard", 0)


def test_b_protection_expires_next_turn():
    """判別: 保護は出たターン限り。次のターン
    （相手のターン）には相手の無制限破壊呪文
    （T256）で離れる。"""
    e = setup(_rules(),
              {"hand": ["T1278"], "mana": list(MANA_B)},
              {"hand": ["T256"],
               "mana": ["T872", "T001", "T001"]})
    _play(e, 0, "T1278")
    _drive_until(e, lambda e: e.s.turn >= 2)
    assert "T1278" in _defns(e, "bz", 0)   # 全体破壊を耐えた
    _cast(e, 1, "T256", "T1278")
    _settle(e)
    assert "T1278" in _defns(e, "graveyard", 0)
    assert "T1278" not in _defns(e, "bz", 0)


def test_b_protection_does_not_extend_to_ally():
    """判別: affects: self なので、出たターンの
    味方（T001 を同じターンに出た状態にして
    ジャオウガの全体破壊を受ける。自身の離脱
    保護を持たない）も守られない。出たターン
    であること自体は保護の理由にならず、
    ジャオウガ自身だけが残る。"""
    e = setup(_rules(),
              {"hand": ["T1278"], "mana": list(MANA_B),
               "bz": ["T001"]},
              {})
    ally = _cid(e, 0, "T001")
    e.s.cards[ally].entered_turn = e.s.turn   # 出たターンにする
    _play(e, 0, "T1278")
    _drive_until(e, lambda e: e.s.turn >= 2)
    assert "T001" in _defns(e, "graveyard", 0)
    assert "T001" not in _defns(e, "bz", 0)
    assert "T1278" in _defns(e, "bz", 0)
