# -*- coding: utf-8 -*-
"""語彙パイロット第906弾: cancel_spell_effect_on_cast（メテオバーンによる呪文の効果取消）— ドリフト、新規語彙なし。

対象 dm19-s03「超神星マーキュリー・ギガブリザード」(pure 1、gap cancel_spell_effect_on_cast)。
公式テキスト:「進化GV-自分のグレートメカオー、グランド・デビル、リキッド・ピープルのいずれか３体を重ねた上に置く。メテオバーン - 呪文の効果が実行される時、このクリーチャーの下にあるカードを１枚選び墓地に置いてもよい。そうした場合、その呪文は効果を失い、持ち主の墓地に置かれる。T・ブレイカー」。

選定（rejects 614件を再センサス。統合作業ブランチ、HEAD 15adfaf0 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、dragheart_equip 2、
hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
dragheart_from_hyperspatial 1、aura_filter 1、outside_game_pack 1、outside_game_music 1）。
pure-1行595件、多重ギャップ行18件。後続候補のうち oni_time（dmex10-024、鬼タイム機構
そのものが未実装）と final_revolution_game_used（dm26rp2-dm001、ゲーム単位の使用追跡
＋「ゲームに負けない」＋離れない防止の複合で重い）は本弾の規模を超えるため見送り。
spell_counter（dmex19-m37）は partial null のため対象外。dm19-s03 を選定。
却下継続: copy_abilities（非均一）、master_j_tornado（GR条項のため範囲外）、
king_cell（新カードタイプ＋合体）、venue_reference（partial null・text 空、データ欠落）、
ignore_spell_effects＋infinite_cost_power（データ欠落＋ムゲンクライム複合）、
ore_evolution（物理ギミック）、look_replacement（見るイベント無し）、
multicolor_mana_buso（ドラグハート条項）、soul_evolution（ソウル属性）。

設計: データ語彙の追加なし。確立済みの形の合成。
- 進化GVは登録済み dm19-007（同 DM19、同文言）の確立形: evolve_from: {races: [3種族]}
  ＋ evolve_count: 3。partial の evolve_from は1種族だけの仮置き（注記「進化GVを表せない
  ため unsupported に残した」）だったが、dm19-007 が同形で登録済みのため解ける。
- メテオバーンは第892・905弾の execute 置換形: replace {when: {event: execute,
  subject: {filter: {types: [spell]}}}, if: {exists: {under_of: self}}, optional: true,
  instead: [move {under_of: self, count: 1} → graveyard, move {ref: event.subject}
  → graveyard]}。公式文に「相手の」限定が無いため when に player は付けない（_match_when
  は player が無ければ何でも通す。第905弾の player: opp 付きとは異なり、自分の呪文も
  取消の対象になる）。
- 検証済み: eval_cond の exists は candidates を呼ぶため exists: {under_of: self} は
  動く（selectors.py:489-490）。defs の cond 検証は exists を selector 検証に回し、
  selector は under_of を許す（defs.py:440）。_execute_replacement は if を
  env {"you": controller, "self": ref(src), "event": rec} で評価する（events.py:124-126）
  ため、下のカードが無い時は置換を諮らない。_raw_move は controller 未指定時に owner を
  controller にするため、墓地への move は持ち主の墓地へ行く。select は count: 1・up_to
  無しだと mn = mx = 1 で選択は強制（候補0件なら空で返る）。
- defs/schema/エンジン/Rust の変更なし。新規 state フィールドなし。
- 範囲外として記録：op_cast_face（スマッシュ・バースト／ラスト・バースト）経由の呪文面の
  唱えは h_play の execute ゲートを通らないため、この置換では無視できない（第902・905弾
  と同じ限定）。

proto T1977（dm19-s03 形）/T1978〜T1980（進化元3種族の素クリーチャー）。
T003（知識の泉・ドロー2）・T1905（素のクリーチャー）は既存プロトを再利用。
テスト設計の罠：triple_breaker キーワードは static 能力（breaks: 3）に展開されるため、
読み込み後の能力一覧では置換は添字 1（'replace:T1977:1'、raw の 0番ではない。第905弾の
blocker と同じずれ）。下のカードが1枚だけの時は choose が自動回答される
（core.py:1341）ため choose_cards は出ない。ターン1にドローはない。
進化の支払い・進化元選択も候補が一意なら決定として出ない（同）。召喚後の main は
手札に唱えられるカードが無ければ pass だけになり決定として出ない（同）ため、main 待ち
の駆動ではターンが進んでドローが増える。出場は状態（bz の一番上）で確認する。
次の番号: パイロット907 / プロト T1981。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

TEXT_906 = ("進化GV-自分のグレートメカオー、グランド・デビル、リキッド・ピープルのいずれか３体を重ねた上に置く。\n"
            "メテオバーン - 呪文の効果が実行される時、このクリーチャーの下にあるカードを１枚選び墓地に置いてもよい。そうした場合、その呪文は効果を失い、持ち主の墓地に置かれる。\n"
            "T・ブレイカー(このクリーチャーはシールドを３枚ブレイクする)")

REPLACE_906 = {
    "kind": "replace",
    "when": {"event": "execute", "subject": {"filter": {"types": ["spell"]}}},
    "if": {"exists": {"under_of": "self"}},
    "optional": True,
    "instead": [
        {"op": "move", "select": {"under_of": "self", "count": 1},
         "to": "graveyard", "reason": "put"},
        {"op": "move", "select": {"ref": "event.subject"},
         "to": "graveyard", "reason": "put"},
    ],
}

FORM_1977 = {
    "id": "T1977", "name": "試験・マーキュリー・ギガブリザード型",
    "types": ["creature", "evolution"], "civs": ["water"], "cost": 5,
    "mana": 1, "power": 15000, "races": ["フェニックス"],
    "evolve_from": {"races": ["グレートメカオー", "グランド・デビル",
                               "リキッド・ピープル"]},
    "evolve_count": 3, "keywords": ["triple_breaker"], "text": TEXT_906,
    "abilities": [copy.deepcopy(REPLACE_906)],
}


def _source(cid, name, race):
    return {"id": cid, "name": name, "types": ["creature"], "civs": ["water"],
            "cost": 3, "mana": 1, "power": 3000, "races": [race], "text": ""}


FORMS = {"T1977": FORM_1977,
         "T1978": _source("T1978", "試験・グレートメカオー", "グレートメカオー"),
         "T1979": _source("T1979", "試験・グランド・デビル", "グランド・デビル"),
         "T1980": _source("T1980", "試験・リキッド・ピープル", "リキッド・ピープル")}


# ---------- 駆動 ----------

class _Plan:
    """決定への回答計画。models: choose_cards で選ぶ defn 部分文字列の列、
    replace: choose_replacement で選ぶキー（'replace:T1977:1' / 'decline'。
    None なら出た時点で失敗）。"""

    def __init__(self, models=None, replace=None):
        self.models = list(models or [])
        self.replace = replace
        self.seen = []


def _answer(e, plan, d):
    """決定 d に計画どおりに答える（第901弾の _answer＋choose_replacement）。"""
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


def _play(e, plan, key, player=0, limit=900, plays=1):
    """main で key を plays 回選んで解決し、最後の解決後の main/attack/charge
    で止める。解決後の決定には答えずにそのまま戻る（第901弾と同形）。"""
    played = 0
    for _ in range(limit):
        d = e.advance()
        if d is None:
            raise AssertionError("game ended before settle")
        keys = [o["key"] for o in d["options"]]
        if played < plays and d["kind"] == "main" and d["player"] == player \
                and key in keys:
            plan.seen.append("main")
            e.answer([keys.index(key)])
            played += 1
            continue
        if played >= plays and d["kind"] in ("main", "attack", "charge"):
            return
        _answer(e, plan, d)
    raise AssertionError("settle not reached")


def _drive_to_main(e, want_key, max_steps=60):
    """want_key（play: で始まるキー）が main 選択肢に出るまで進める。出なければ None。
    （第903弾と同形）"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            if any(k.startswith(want_key) for k in keys):
                return d, keys
            e.answer([keys.index("pass")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return None, None


def _wait_top(e, defn, p, max_steps=60):
    """defn が p の bz の一番上に出るまで進める。進化の支払い・進化元選択は
    候補が一意なら決定として出ない（core.py:1341）。出場後の main は手札に
    唱えられるカードが無ければ pass だけになり決定として出ない（同）ため、
    main 待ちではなく出場を状態で確認する。"""
    for _ in range(max_steps):
        if defn in _tops(e, p):
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] in ("pay_mana", "choose_evo_source"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{defn} did not enter bz")


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped(e, zone, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist(zone, p)
            if e.s.cards[c].defn == defn]


def _by_defn(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _tops(e, p):
    return sorted(e.s.cards[c].defn for c in e.bz_tops(p))


def _under(e, top_defn, p):
    top = _by_defn(e, "bz", p, top_defn)
    return [e.s.cards[u].defn for u in e.s.cards[top].under]


def _stack(e, top_defn, under_defns, p):
    """top_defn の下に under_defns を重ねる（第903弾の _stack の複数枚版）。"""
    top = _by_defn(e, "bz", p, top_defn)
    unders = [_by_defn(e, "bz", p, u) for u in under_defns]
    e.s.cards[top].under = unders
    for u in unders:
        e.s.cards[u].top_of = top
    return top


# ---------- 形 ----------

def test_pilot906_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot906_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot906_form_matches_json_schema():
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


# ---------- 実挙動 ----------

def test_pilot906_evolve_gv(rules):
    """進化GV: 3種族の進化元3体に重ねて T1977 が出る。下は3枚。"""
    e = setup(rules, {"bz": ["T1978", "T1979", "T1980"], "hand": ["T1977"],
                      "mana": ["T003"] * 5}, {}, seed=906)
    d, keys = _drive_to_main(e, "play:T1977")
    assert d is not None
    e.answer([next(i for i, k in enumerate(keys)
                  if k.startswith("play:T1977"))])
    _wait_top(e, "T1977", 0)
    assert _tops(e, 0) == ["T1977"]
    assert sorted(_under(e, "T1977", 0)) == ["T1978", "T1979", "T1980"]


def test_pilot906_opponent_spell_negated(rules):
    """相手が唱えた呪文は置換される（呪文は墓地へ、解決しない＝ドロー無し。
    下のカード1枚が墓地へ。支払ったマナはタップされたまま）。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1977", "T1978", "T1979", "T1980"]}, seed=906)
    _stack(e, "T1977", ["T1978", "T1979", "T1980"], p=1)
    plan = _Plan(models=["T1978"], replace="replace:T1977:1")
    _play(e, plan, "play:T003")
    assert plan.seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "mana", 0) == ["T003", "T003"]
    assert sorted(_tapped(e, "mana", 0, "T003")) == [True, True]
    assert _tops(e, 1) == ["T1977"]
    assert _under(e, "T1977", 1) == ["T1979", "T1980"]
    assert _zone_defns(e, "graveyard", 1) == ["T1978"]


def test_pilot906_opponent_spell_declined(rules):
    """置換を断れば呪文は通常どおり解決する（ドロー2枚、墓地へ）。
    ギガブリザードは場に残り、下は3枚のまま。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1977", "T1978", "T1979", "T1980"]}, seed=906)
    _stack(e, "T1977", ["T1978", "T1979", "T1980"], p=1)
    plan = _Plan(replace="decline")
    _play(e, plan, "play:T003")
    assert plan.seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _tops(e, 1) == ["T1977"]
    assert _under(e, "T1977", 1) == ["T1978", "T1979", "T1980"]


def test_pilot906_own_spell_negated(rules):
    """自分の呪文も置換される（公式文に「相手の」限定が無い。第905弾との違い）。
    下の T1979 を墓地へ置き、自分の T003 を取消す。"""
    e = setup(rules, {"bz": ["T1977", "T1978", "T1979", "T1980"],
                      "hand": ["T003"], "mana": ["T003", "T003"]},
              {}, seed=906)
    _stack(e, "T1977", ["T1978", "T1979", "T1980"], p=0)
    plan = _Plan(models=["T1979"], replace="replace:T1977:1")
    _play(e, plan, "play:T003")
    assert plan.seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "graveyard", 0) == ["T003", "T1979"]
    assert _tops(e, 0) == ["T1977"]
    assert _under(e, "T1977", 0) == ["T1978", "T1980"]


def test_pilot906_no_under_no_offer(rules):
    """下が空になると置換は諮られない（if: exists が当たらない）。
    1枚目を取消した後の2枚目は通常どおり解決する。"""
    e = setup(rules, {"hand": ["T003", "T003"], "mana": ["T003"] * 4},
              {"bz": ["T1977", "T1978"]}, seed=906)
    _stack(e, "T1977", ["T1978"], p=1)
    plan = _Plan(replace="replace:T1977:1")
    _play(e, plan, "play:T003", plays=2)
    assert plan.seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003", "T003"]
    assert _tops(e, 1) == ["T1977"]
    assert _under(e, "T1977", 1) == []
    assert _zone_defns(e, "graveyard", 1) == ["T1978"]


def test_pilot906_creature_not_negated(rules):
    """相手クリーチャーの召喚は置換されない（置換の諮問自体が出ない）。"""
    e = setup(rules, {"hand": ["T1905"], "mana": ["T1905"]},
              {"bz": ["T1977", "T1978", "T1979", "T1980"]}, seed=906)
    _stack(e, "T1977", ["T1978", "T1979", "T1980"], p=1)
    plan = _Plan()
    _play(e, plan, "play:T1905")
    assert "choose_replacement" not in plan.seen
    assert _tops(e, 0) == ["T1905"]
    assert _zone_defns(e, "mana", 0) == ["T1905"]
    assert _tops(e, 1) == ["T1977"]
