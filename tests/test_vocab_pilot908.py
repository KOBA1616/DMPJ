# -*- coding: utf-8 -*-
"""語彙パイロット第908弾: spell_counter（コスト一致ジョーカーズ捨てによる呪文の効果取消）— 新規語彙（最小のエンジン拡張）。

※ 親タスクでは第907弾として指示されたが、着手時点で並行エージェントが
第907弾 trigger_negation（dmex08-152）を同一ツリーで実施中（未コミット、
tests/test_vocab_pilot907.py・dmsim/engine/events.py・dmsim/base/types.py）
だったため、衝突を避けて第908弾として実施する。proto T1984〜T1988 は
並行作業の T1981〜T1983 の後に append した（同エージェントの
「次の番号: パイロット908 / プロト T1984」と一致）。

対象 dmex19-m37「オラマッハ・ザ・ジョニー」(pure 1、gap spell_counter、partial なし)。
公式テキスト:「T・ブレイカー／マスター・マッハファイター（このクリーチャーは、出たターンの間、タップまたはアンタップしているクリーチャーを攻撃できる。このターン、このクリーチャーがバトルに勝った時、アンタップし、相手のシールドを１つブレイクする）／このクリーチャーが出た時、カードを１枚自分のマナゾーンから手札に戻す。／相手が呪文を唱えた時、その呪文とコストが同じジョーカーズ・カードを１枚、自分の手札から捨ててもよい。そうしたら、その呪文は効果を失う。」

選定: rejects 613件（HEAD 3f7b8a9d 基点）。spell_counter は pure 1。
他の条項は既存語彙で表せる。
- T・ブレイカー: keywords: [triple_breaker]。
- マスター・マッハファイター: 登録済み dm22rp1-071（同一文言）の確立形。
  trigger {move to bz, subject: self} → modify self allow attack_creature
  other {tapped: false}, duration end_of_turn。
- 出た時マナ回収: trigger {move to bz, subject: self} → move {zone: mana,
  owner: you, count: 1} → hand, reason: return。
- バトル勝利時: trigger {event: battle_win, subject: self}（dm23-007 の確立形）
  → untap self ＋ break {player: opp, count: 1}。

設計: 呪文カウンターは第892/905/906弾の execute 置換形を再利用するが、
「コストが同じ」条件は既存語彙では正確に表せないことを測定で確認した。
- filter キー cost_eq_ref（第880弾）は vars 経由の参照しか読まない
  （selectors.py:795-797）。置換の env（events.py: _execute_replacement）
  は vars: {} で event.subject を vars に持たないため、{ref: "event.subject"}
  は当たらない。
- さらに測定で判明した第880弾の潜在バグ: candidates() のフィルタ事前解決が
  辞書値のフィルタをすべて eval_expr に通すため、cost_eq_ref を含む select は
  ValueError: bad expr {'ref': 'x'} で落ちる（filter_match 直では動く）。
  登録済み dm25ex2-066 とプロト T1884 の cost_eq_ref 付き select はこの経路で
  壊れている（第880弾はキー存在の表明だけで実挙動テストなし）。
最小のエンジン拡張（新規データ語彙なし、defs/schema 変更なし）:
(1) selectors.py の cost_eq_ref 分岐で _expr_refs を使う（vars／self／
  event.* を統一的に解決。第880弾の {ref: x} 形は従来どおり動く）。
(2) candidates() のフィルタ事前解決は式である辞書値だけを eval_expr する
  （_EXPR_KEYS を持つ辞書だけ。{ref: ...} 等は素通し）。6箇所すべてに適用。
置換形:
  replace {when: {event: execute, player: opp, subject: {filter: {types:
  [spell]}}}, if: {exists: {zone: hand, owner: you, filter: {races:
  [ジョーカーズ], cost_eq_ref: {ref: event.subject}}}}, optional: true,
  instead: [move {select: {zone: hand, owner: you, filter: 同上, count: 1}}
  → graveyard (discard), move {ref: event.subject} → graveyard (put)]}
  if の exists ゲートにより、一致する手札が無ければ置換は諮られない。
  op_cast_face 経由の呪文は execute ゲートを通らない（第902・905弾と同じ限定）。
- defs/schema/Rust の変更なし。新規 state フィールドなし。Rust は
  cost_eq_ref を知らないため該当カードは Python フォールバック扱い
  （rust_stamp は従来どおり stale）。
- 範囲外として記録: なし。

proto T1984（dmex19-m37 形）/T1985（ジョーカーズ・コスト2）/
T1986（ジョーカーズ・コスト5）/T1987（非ジョーカーズ・コスト2）/
T1988（ジョーカーズ・コスト3）。T003（コスト2・ドロー2の呪文）・
T006（コスト3・相手パワー4000以下1体破壊の呪文）・T1905（素クリーチャー・
パワー1000）は既存プロトを再利用。
テスト設計の罠：triple_breaker キーワードは static 能力に展開されるため、
読み込み後の能力一覧では置換は添字 4（'replace:T1984:4'、raw の 3番ではない。
第905/906弾のずれと同型）。pay_mana は候補が一意でなければ決定として出る
（core.py:1341）ため [0] で答える。ターン1にドローはない。マナ支払いは
8枚中7枚が T003・1枚が自然の T068 で、T068 を含む組み合わせだけが通る。
T006 は火文明のためマナに火の T1905 を1枚混ぜる（水だけでは支払えない）。
次の番号: パイロット909 / プロト T1989。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

TEXT_908 = ("T・ブレイカー\n"
            "マスター・マッハファイター（このクリーチャーは、出たターンの間、タップまたはアンタップしているクリーチャーを攻撃できる。このターン、このクリーチャーがバトルに勝った時、アンタップし、相手のシールドを１つブレイクする）\n"
            "このクリーチャーが出た時、カードを１枚自分のマナゾーンから手札に戻す。\n"
            "相手が呪文を唱えた時、その呪文とコストが同じジョーカーズ・カードを１枚、自分の手札から捨ててもよい。そうしたら、その呪文は効果を失う。")

JOKERS_COST_FILTER = {"races": ["ジョーカーズ"],
                      "cost_eq_ref": {"ref": "event.subject"}}

REPLACE_908 = {
    "kind": "replace",
    "when": {"event": "execute", "player": "opp",
             "subject": {"filter": {"types": ["spell"]}}},
    "if": {"exists": {"zone": "hand", "owner": "you",
                      "filter": copy.deepcopy(JOKERS_COST_FILTER)}},
    "optional": True,
    "instead": [
        {"op": "move",
         "select": {"zone": "hand", "owner": "you",
                    "filter": copy.deepcopy(JOKERS_COST_FILTER), "count": 1},
         "to": "graveyard", "reason": "discard"},
        {"op": "move", "select": {"ref": "event.subject"},
         "to": "graveyard", "reason": "put"},
    ],
}

FORM_1984 = {
    "id": "T1984", "name": "試験・オラマッハ・ザ・ジョニー型",
    "types": ["creature"], "civs": ["nature"], "cost": 8, "mana": 1,
    "power": 13000, "races": ["ジョーカーズ"],
    "keywords": ["triple_breaker"], "text": TEXT_908,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"allow": [{"action": "attack_creature",
                                        "other": {"tapped": False}}]},
                     "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "mana", "owner": "you", "count": 1},
                     "to": "hand", "reason": "return"}]},
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "effect": [{"op": "untap", "select": {"ref": "self"}},
                    {"op": "break", "player": "opp", "count": 1}]},
        copy.deepcopy(REPLACE_908),
    ],
}


def _jokers(cid, name, cost, power):
    return {"id": cid, "name": name, "types": ["creature"], "civs": ["nature"],
            "cost": cost, "mana": 1, "power": power, "races": ["ジョーカーズ"],
            "text": ""}


def _plain(cid, name, cost, power):
    return {"id": cid, "name": name, "types": ["creature"], "civs": ["fire"],
            "cost": cost, "mana": 1, "power": power, "races": ["テスト"],
            "text": ""}


FORMS = {"T1984": FORM_1984,
         "T1985": _jokers("T1985", "試験・ジョーカーズ2", 2, 2000),
         "T1986": _jokers("T1986", "試験・ジョーカーズ5", 5, 4000),
         "T1987": _plain("T1987", "試験・非ジョーカーズ2", 2, 2000),
         "T1988": _jokers("T1988", "試験・ジョーカーズ3", 3, 3000)}


# ---------- 駆動 ----------

class _Plan:
    """決定への回答計画。models: choose_cards で選ぶ defn 部分文字列の列、
    replace: choose_replacement で選ぶキー（'replace:T1984:4' / 'decline'。
    None なら出た時点で失敗）。plays: main で選ぶ play: キーの列。
    attacks: (player, attacker_defn, target_defn) の列。"""

    def __init__(self, models=None, replace=None, plays=None, attacks=None):
        self.models = list(models or [])
        self.replace = replace
        self.plays = list(plays or [])
        self.attacks = list(attacks or [])
        self.seen = []
        self.attack_keys = []


def _answer(e, plan, d):
    """決定 d に計画どおりに答える（第906弾の _answer＋第626弾の型）。"""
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
    elif k == "choose_replacement":
        assert plan.replace is not None, \
            f"unexpected choose_replacement: {keys}"
        e.answer([keys.index(plan.replace)])
    elif k == "choose_evo_source":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _drive(e, plan, stop=None, limit=900):
    """計画どおりに駆動し、stop(e) が真になったら止める（第626弾の _drive
    ＋第906弾の main プレイを統合）。"""
    for _ in range(limit):
        if stop is not None and stop(e):
            return plan
        d = e.advance()
        if d is None or e.s.result is not None:
            return plan
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            plan.attack_keys.append(list(keys))
        if kind == "main" and plan.plays and d.get("player") == 0:
            key = plan.plays[0]
            if key in keys:
                plan.plays.pop(0)
                plan.seen.append("main")
                e.answer([keys.index(key)])
                continue
        if kind == "attack" and plan.attacks:
            p, atk, tgt = plan.attacks[0]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    plan.attacks.pop(0)
                    plan.seen.append("attack")
                    e.answer([keys.index(want)])
                    continue
        _answer(e, plan, d)
    raise AssertionError("drive did not settle")


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _by_defn(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _tops(e, p):
    return sorted(e.s.cards[c].defn for c in e.bz_tops(p))


def _tapped(e, zone, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist(zone, p)
            if e.s.cards[c].defn == defn]


def _in_hand(e, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist("hand", p))


# ---------- 形 ----------

def test_pilot908_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot908_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot908_form_matches_json_schema():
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


def test_pilot908_cost_eq_ref_event_subject(rules):
    """cost_eq_ref が event.subject を解決できる（本弾の最小拡張）。
    参照カード（T003・コスト2）と同コストの T1985 だけが当たる。"""
    e = setup(rules, {"hand": ["T1985", "T1986", "T1987"]}, {}, seed=908)
    t003 = next(c for c in e.zlist("hand", 0))
    # 呪文に見立てた参照（コスト2の T003 自身を event.subject とする）
    env = {"you": 0, "event": {"subject": e.s.ref(t003)}, "vars": {}}
    got = e.candidates({"zone": "hand", "owner": "you",
                        "filter": copy.deepcopy(JOKERS_COST_FILTER)}, env)
    assert [e.s.cards[c].defn for c in got] == ["T1985"]


# ---------- 実挙動 ----------

def test_pilot908_enter_returns_mana(rules):
    """出た時: マナ1枚が手札に戻る（支払い後に1枚残るので自動回答）。"""
    e = setup(rules, {"hand": ["T1984"],
                      "mana": ["T003"] * 8 + ["T068"]},
              {"bz": ["T1905"]}, seed=908)
    plan = _Plan(plays=["play:T1984"])
    _drive(e, plan, stop=lambda e: "T1984" in _tops(e, 0)
           and _zone_defns(e, "hand", 0) == ["T003"])
    assert _tops(e, 0) == ["T1984"]
    assert _zone_defns(e, "hand", 0) == ["T003"]
    assert len(e.zlist("mana", 0)) == 8
    # 支払いは8枚中7枚をタップし、残る1枚（アンタップ）が手札に戻るのでは
    # なく、戻されたのはタップ済みの1枚。残るマナはタップ7枚＋アンタップ1枚。
    assert sum(1 for c in e.zlist("mana", 0)
               if e.s.cards[c].tapped) == 7


def test_pilot908_mach_fighter_attacks_untapped(rules):
    """マスター・マッハファイター: 出たターン、アンタップしている相手
    クリーチャーを攻撃できる（通常はタップしたものだけが対象）。"""
    e = setup(rules, {"hand": ["T1984"],
                      "mana": ["T003"] * 8 + ["T068"]},
              {"bz": ["T1905"]}, seed=908)
    assert _tapped(e, "bz", 1, "T1905") == [False]
    plan = _Plan(plays=["play:T1984"])
    _drive(e, plan, stop=lambda e: bool(plan.attack_keys))
    assert plan.attack_keys, "attack decision never offered"
    assert "attack:T1984:T1905" in plan.attack_keys[0]


def test_pilot908_battle_win_untap_break(rules):
    """バトル勝利時: アンタップし、相手のシールドを1つブレイクする。
    敗者 T1905 は破壊される。"""
    e = setup(rules, {"hand": ["T1984"],
                      "mana": ["T003"] * 8 + ["T068"],
                      "shield": ["T001"] * 5},
              {"bz": ["T1905"], "shield": ["T001"] * 5}, seed=908)
    plan = _Plan(plays=["play:T1984"], attacks=[(0, "T1984", "T1905")])
    _drive(e, plan, stop=lambda e: _in_hand(e, 1, "T001")
           and len(e.zlist("shield", 1)) == 4
           and not e.s.cards[_by_defn(e, "bz", 0, "T1984")].tapped)
    assert plan.seen.count("attack") == 1
    assert _zone_defns(e, "graveyard", 1) == ["T1905"]
    assert not e.s.cards[_by_defn(e, "bz", 0, "T1984")].tapped
    assert len(e.zlist("shield", 1)) == 4
    # ブレイクされたシールド1枚＋ターン2開始のドロー1枚（どちらも T001）。
    # ブレイク解決とターン遷移が同一 advance 内で進むため、停止時点では
    # すでにターン2のドローが済んでいる。
    assert _zone_defns(e, "hand", 1) == ["T001", "T001"]


def test_pilot908_spell_counter_accept(rules):
    """相手の T003（コスト2）を唱えた時、コスト2のジョーカーズ T1985 を
    捨てて取消す。呪文は墓地へ、解決しない＝ドロー無し。コスト5の T1986
    と非ジョーカーズ・コスト2の T1987 は捨て札候補にならない
    （候補が1枚だけなので choose は自動回答）。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1984"], "hand": ["T1985", "T1986", "T1987"]},
              seed=908)
    plan = _Plan(plays=["play:T003"], replace="replace:T1984:4")
    _drive(e, plan, stop=lambda e: _zone_defns(e, "graveyard", 0) == ["T003"]
           and _zone_defns(e, "graveyard", 1) == ["T1985"])
    assert plan.seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "graveyard", 1) == ["T1985"]
    # 置換解決とターン遷移が同一 advance 内で進むため、停止時点ではすでに
    # ターン2のドローが済んでいる（p1 の手札はドロー1枚＋残り2枚）。
    assert _zone_defns(e, "hand", 1) == ["T001", "T1986", "T1987"]
    assert _tops(e, 1) == ["T1984"]


def test_pilot908_spell_counter_decline(rules):
    """置換を断れば呪文は通常どおり解決する（ドロー2枚、墓地へ）。
    手札のジョーカーズは残る。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1984"], "hand": ["T1985", "T1986", "T1987"]},
              seed=908)
    plan = _Plan(plays=["play:T003"], replace="decline")
    _drive(e, plan, stop=lambda e: _zone_defns(e, "hand", 0) == ["T001", "T001"])
    assert plan.seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "graveyard", 1) == []
    # 停止時点ではすでにターン2のドローが済んでいる（p1 の手札はドロー1枚＋3枚）。
    assert _zone_defns(e, "hand", 1) == ["T001", "T1985", "T1986", "T1987"]
    assert _tops(e, 1) == ["T1984"]


def test_pilot908_spell_counter_no_match(rules):
    """一致する手札が無ければ置換は諮られない（if: exists が当たらない）。
    コスト5のジョーカーズしか無く、コスト2の呪文は通常どおり解決する。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1984"], "hand": ["T1986"]}, seed=908)
    plan = _Plan(plays=["play:T003"], replace=None)
    _drive(e, plan, stop=lambda e: _zone_defns(e, "hand", 0) == ["T001", "T001"])
    assert "choose_replacement" not in plan.seen
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    # 停止時点ではすでにターン2のドローが済んでいる（p1 の手札はドロー1枚＋1枚）。
    assert _zone_defns(e, "hand", 1) == ["T001", "T1986"]
    assert _tops(e, 1) == ["T1984"]


def test_pilot908_spell_counter_wrong_cost(rules):
    """コスト3の呪文 T006 に対し、コスト2・コスト5のジョーカーズしか無ければ
    置換は諮られない。T006 は解決し、相手のパワー1000の T1905 を破壊する。"""
    e = setup(rules, {"hand": ["T006"], "mana": ["T1905", "T003", "T003"]},
              {"bz": ["T1984", "T1905"], "hand": ["T1985", "T1986"]},
              seed=908)
    plan = _Plan(plays=["play:T006"], replace=None)
    _drive(e, plan, stop=lambda e: _zone_defns(e, "graveyard", 1) == ["T1905"])
    assert "choose_replacement" not in plan.seen
    assert _zone_defns(e, "graveyard", 0) == ["T006"]
    assert _zone_defns(e, "graveyard", 1) == ["T1905"]
    assert _tops(e, 1) == ["T1984"]


def test_pilot908_spell_counter_cost3_accept(rules):
    """コスト3の呪文 T006 を、コスト3のジョーカーズ T1988 を捨てて取消す。
    T1905 は破壊されずに残る。"""
    e = setup(rules, {"hand": ["T006"], "mana": ["T1905", "T003", "T003"]},
              {"bz": ["T1984", "T1905"], "hand": ["T1988", "T1985"]},
              seed=908)
    plan = _Plan(plays=["play:T006"], replace="replace:T1984:4")
    _drive(e, plan, stop=lambda e: _zone_defns(e, "graveyard", 0) == ["T006"]
           and _zone_defns(e, "graveyard", 1) == ["T1988"])
    assert plan.seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "graveyard", 0) == ["T006"]
    assert _zone_defns(e, "graveyard", 1) == ["T1988"]
    # 停止時点ではすでにターン2のドローが済んでいる（p1 の手札はドロー1枚＋1枚）。
    assert _zone_defns(e, "hand", 1) == ["T001", "T1985"]
    assert _tops(e, 1) == ["T1905", "T1984"]
