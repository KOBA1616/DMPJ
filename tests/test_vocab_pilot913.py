# -*- coding: utf-8 -*-
"""第913弾: soul_evolution — ソウル特性＋フィルタ `souls_share_ref`＋`enter_mana_tapped` 配線
（dm39-005 ファイナル・ドッペル）— 新規語彙あり（最小）。

選定（rejects 607件を再センサス。統合ブランチ、HEAD 5cbfd40e 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
  hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
  outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、
  dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、aura_filter 1、outside_game_pack 1、outside_game_music 1、
  cast_aura_from_graveyard 1、choujigen_shoukan 1、s_class_invasion_hyperdimensional 1、
  revenge_chance_hyperdimensional 1。pure-1行は約580件、多重は約20件。
- 却下継続（第896・912弾の記録＋再確認）: copy_abilities (2、非均一）、
  master_j_tornado (2、GR召喚3回を含むため範囲外）、king_cell (2、新カードタイプ＋
  合体召喚）、venue_reference (2、partial null・text 空でデータ欠落）、
  ignore_spell_effects＋infinite_cost_power (2、多重・partial null）、
  ore_evolution (1、物理ギミック）、look_replacement (1、見るイベント自体が
  エンジンに無い）、multicolor_mana_buso (1、ドラグハート条項を含むため範囲外）、
  enters_replacement (1、超次元条項を含むため範囲外）、wd_field (1、WDフィールドの
  反転機構）、super_s_back (1、ドラグハート条項を含むため範囲外）、
  extra_turn_restriction (1、セイバー対象が ??? でデータ欠落）、
  double_power (1、第2条項が他カードのテキスト改変）、battle_power_external_count
  (1、実在の登録者数を参照）、opponent_chooses_unused_mode (1、GR・サイキックを
  含むモーダル）、ddd_conditional_grant (1、declare の静的付与＋攻撃中コスト連動
  の複合）、win_replacement_grandchild (1、現実世界の孫を条件にする）、
  ninja_k (1、跳次元召喚を含むため範囲外）、wondouble (1、両面呪文の同時実行は
  唱えフロー手術）、discard_replacement_summon (1、捨て置換の束捕捉が未検証）、
  distinct_soul_count_condition (1、ソウル数の数え方と超魂Xの複合）、
  jigoku_henrei (1、「能力を使った時」の分岐は別イベント）、
  holy_field_grant_unspecified (1、「能力を持つ」の付与対象が文面で特定できない）、
  sst_as_if_no_shield (1、partial null・text 空）。
- 選定: dm39-005「ファイナル・ドッペル」（pure 1）。ソウルは種族とは別の特性
  （H・ソウル等6種＋後発の特殊4種。公式 wiki「ソウル」: 覚醒編の特性で、システム
  的には種族とほぼ同じ）。本カードは6種すべてを持つ。同じソウルを1つでも持つ
  ことが進化元条件と攻撃時誘発の両方の核で、均一な1機構に収まる。

設計（新規語彙＋最小エンジン修正、3点）:
- 面項目 `souls`（defs Face／CardDef＋SOULS 列挙＋schema＋監査）: ソウル名の
  リスト。dm39-005 は6種すべて。印刷特性で読む（fdef）。効果による付与・変更は
  無いため chars には載せない。Rust の特性既定形にも触れない。
- フィルタキー `souls_share_ref: {ref: ...}`（FILTER_KEYS＋selectors.py）:
  参照カードとソウルを1つ以上共有する。cost_eq_ref（第880弾）と同形で
  _expr_refs を使い、env が無ければ不一致（フェイルクローズ）。
- `_evo_match` の env 受け渡し（turn.py）: evo がある時は env={"self": ref(evo)}
  を filter_match に渡す（_evo_race_waived／_evo_civ_waived にも通す）。
  evo_source_of／evolves_from の呼び出し側は既に evo を渡しているため、そちら
  の経路でも同じく動く。evo 無しは従来どおり env 無し。
- 面項目 `enter_mana_tapped`（defs＋schema＋監査＋events.py）: 「マナゾーンに
  置く時、このカードはタップして置く」。置く時点でタップ（opp_mana_tapped の
  隣に1行）。登録済み dm10-037／dm10-041 は文面のみで、護聖古龍 ボンガボンガ
  だけが enter_mana_tapped: true を持つが未配線の死に項目だったため、本弾の
  監査登録で既知の監査失敗も解消する
  （test_every_converted_top_level_field_is_known_to_the_audit）。
- 攻撃時誘発は確立形の合成: {event: attack, subject: self}＋may＋discard
  {zone: hand, count: 2, filter: {types: [creature], souls_share_ref: {ref: self}}}
  ＋untap {ref: self}。W・ブレイカーはキーワード double_breaker。

結論（新規語彙あり、最小エンジン修正）:
- proto T2012（ドッペル形）／T2013（H・ソウル バニラ）／T2014（M・ソウル
  バニラ）／T2015（ソウル無しバニラ）。次の番号: パイロット914／プロト T2016。
- dm39-005 の提出（FORM_913 as-is、補完 text＋abilities のみ、alias なし）は
  ラウンド831で行うこと。
- テスト設計の罠: (1) 進化の支払いは水1＋自然1を含む7マナ（多色の罠と同系）。
  (2) ask は mn==mx==候補数だと決定を出さず自動選択するため、捨てる選択肢を
  観測するには候補を3体以上にすること。候補がちょうど2体の時は may を断る
  側で確かめること。(3) 攻撃時誘発はブロック／ブレイクより先に解決するため、
  停止時点では相手シールドはまだ減っていない。(4) 進化したカードは bz の
  トップが T2012 で、進化元 T2013 は under に入る（_defns の bz は under も
  含むため、トップは bz_tops で見る）。(5) op discard はマクロ（move＋reason:
  discard）に展開されるため OPS には無い（第765弾の注記はマクロ以前のもの）。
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

SOULS_6 = ["H・ソウル", "M・ソウル", "E・ソウル", "K・ソウル", "W・ソウル", "B・ソウル"]
TEXT_2012 = ("マナゾーンに置く時、このカードはタップして置く。\n"
             "進化-このクリーチャーと同じソウルをひとつでも持つ自分のクリーチャー１体の上に置く。\n"
             "このクリーチャーが攻撃する時、このクリーチャーと同じソウルをひとつでも持つクリーチャーを２体、自分の手札から捨ててもよい。そうした場合、このクリーチャーをアンタップする。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)")


def _attack_trigger():
    return {"kind": "trigger",
            "when": {"event": "attack", "subject": "self"},
            "effect": [{"op": "may",
                        "body": [{"op": "discard",
                                  "select": {"zone": "hand", "owner": "you",
                                             "chooser": "you", "count": 2,
                                             "filter": {"types": ["creature"],
                                                        "souls_share_ref": {"ref": "self"}}}},
                                 {"op": "untap", "select": {"ref": "self"}}]}]}


FORM_2012 = {
    "id": "T2012", "name": "試験・ファイナル・ドッペル型",
    "types": ["creature", "evolution"], "civs": ["water", "nature"],
    "cost": 7, "power": 8000, "races": ["ソウル・コマンド"], "mana": 1,
    "keywords": ["double_breaker"], "souls": SOULS_6,
    "enter_mana_tapped": True,
    "evolve_from": {"souls_share_ref": {"ref": "self"}},
    "text": TEXT_2012,
    "abilities": [_attack_trigger()],
}


def _vanilla(did, name, civs, races, souls=None):
    d = {"id": did, "name": name, "types": ["creature"], "civs": civs,
         "cost": 2, "power": 2000, "races": races, "mana": 1, "text": ""}
    if souls:
        d["souls"] = souls
    return d


FORMS = {
    "T2012": FORM_2012,
    "T2013": _vanilla("T2013", "試験・Hソウルバニラ型", ["water"],
                      ["リキッド・ピープル"], ["H・ソウル"]),
    "T2014": _vanilla("T2014", "試験・Mソウルバニラ型", ["nature"],
                      ["ジャイアント"], ["M・ソウル"]),
    "T2015": _vanilla("T2015", "試験・ソウル無しバニラ型", ["fire"],
                      ["ドラゴン"]),
}


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _bz_top_defns(e, p):
    return sorted(e.s.cards[c].defn for c in e.bz_tops(p))


def _cid(e, did, zone, p):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == did:
            return c
    return None


def _tapped(e, did, zone, p):
    c = _cid(e, did, zone, p)
    return None if c is None else bool(e.s.cards[c].tapped)


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _under_defns(e, did, p):
    c = _cid(e, did, "bz", p)
    if c is None:
        return []
    return sorted(e.s.cards[u].defn for u in e.s.cards[c].under)


def _answer(e, d, st):
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "main":
        played = st.setdefault("played", [])
        specs = st.get("play_specs")
        if specs is None:
            specs = [{"player": st.get("play_player", 0),
                      "keys": st.get("play_keys", []),
                      "times": st.get("play_times",
                                      len(st.get("play_keys", [])))}]
        for i, spec in enumerate(specs):
            if d["player"] != spec.get("player", 0):
                continue
            if len(played) <= i:
                played.extend([[] for _ in range(i - len(played) + 1)])
            if len(played[i]) >= spec.get("times", len(spec.get("keys", []))):
                continue
            hit = [key for key in spec.get("keys", []) if key in keys]
            if hit:
                played[i].append(hit[0])
                e.answer([keys.index(hit[0])])
                return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "charge":
        if d["player"] == st.get("charge_player", 0):
            hit = [key for key in st.get("charge_keys", []) if key in keys]
            if hit:
                e.answer([keys.index(hit[0])])
                return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "pay_mana":
        e.answer([0])
    elif k == "choose_evo_source":
        e.answer([0])
    elif k == "yes_no":
        st["yes_no_seen"] = st.get("yes_no_seen", 0) + 1
        e.answer([keys.index(st.get("yes_no_answer", "yes"))])
    elif k == "choose_cards":
        if st.get("choose_max"):
            e.answer(list(range(d.get("max", d.get("min", 1)))))
        else:
            e.answer(list(range(d.get("min", 1))))
    elif k == "attack" and st.get("attack_keys"):
        if st.get("attacked", 0) < len(st["attack_keys"]):
            want = st["attack_keys"][st.get("attacked", 0)]
            if want in keys:
                st["attacked"] = st.get("attacked", 0) + 1
                e.answer([keys.index(want)])
                return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "block":
        if "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, record=None, maxn=800):
    for _ in range(maxn):
        if e.s.result is not None:
            return "result"
        if stop and stop(e):
            return "stop"
        d = e.advance()
        if d is None:
            return "done"
        if record is not None:
            record.append(d)
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


# ---------- 形 ----------

def test_pilot913_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot913_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot913_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_2012)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot913_bad_souls_rejected():
    bad = copy.deepcopy(FORM_2012)
    bad["souls"] = ["X・ソウル"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot913_bad_enter_mana_tapped_rejected():
    bad = copy.deepcopy(FORM_2012)
    bad["enter_mana_tapped"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot913_bad_filter_key_rejected():
    bad = copy.deepcopy(FORM_2012)
    bad["evolve_from"] = {"souls_share": {"ref": "self"}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動: ソウル共有の進化 ----------

def test_pilot913_evolve_from_soul(rules):
    """ソウルを共有するクリーチャーの上に進化できる。支払い7マナは全タップ。
    進化元は under に入る。"""
    e = setup(rules, {"bz": ["T2013"], "hand": ["T2012"],
                      "mana": ["T2013"] * 4 + ["T2014"] * 3,
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=913)
    st = {"play_keys": ["play:T2012"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2012" in _defns(e_, "bz", 0))
    assert _bz_top_defns(e, 0) == ["T2012"]
    assert _under_defns(e, "T2012", 0) == ["T2013"]
    assert _defns(e, "hand", 0) == []
    assert _tapped_mana(e, 0) == 7


def test_pilot913_evolve_from_no_soul(rules):
    """ソウルを持たないクリーチャーの上には進化できない。出す選択肢自体が無い。"""
    e = setup(rules, {"bz": ["T2015"], "hand": ["T2012"],
                      "mana": ["T2013"] * 4 + ["T2014"] * 3,
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=913)
    st = {"play_keys": ["play:T2012"], "play_times": 1}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert _defns(e, "hand", 0) == ["T2012"]
    assert _defns(e, "bz", 0) == ["T2015"]
    assert _tapped_mana(e, 0) == 0


# ---------- 実挙動: マナに置く時タップ ----------

def test_pilot913_enter_mana_tapped(rules):
    """チャージでマナに置いた T2012 はタップして置かれる。"""
    e = setup(rules, {"hand": ["T2012"], "mana": ["T001"] * 2,
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=913)
    st = {"charge_keys": ["charge:T2012"]}
    _drive(e, st, stop=lambda e_: "T2012" in _defns(e_, "mana", 0))
    assert _defns(e, "mana", 0) == ["T001", "T001", "T2012"]
    assert _tapped(e, "T2012", "mana", 0) is True
    assert _tapped(e, "T001", "mana", 0) is False


# ---------- 実挙動: 攻撃時誘発（ソウル共有2体を捨ててアンタップ） ----------

def test_pilot913_attack_discards_two_and_untaps(rules):
    """攻撃時、ソウルを共有する手札2体を捨ててアンタップする。捨てた2体は墓地へ。"""
    e = setup(rules, {"bz": ["T2012"], "hand": ["T2013", "T2014"],
                      "mana": ["T001"] * 2, "shield": ["T001"]},
              {"shield": ["T001"] * 5}, seed=913)
    st = {"attack_keys": ["attack:T2012:player"]}
    _drive(e, st, stop=lambda e_: _tapped(e_, "T2012", "bz", 0) is False
           and _defns(e_, "graveyard", 0) == ["T2013", "T2014"])
    assert _defns(e, "bz", 0) == ["T2012"]
    assert _defns(e, "hand", 0) == []
    assert _defns(e, "graveyard", 0) == ["T2013", "T2014"]
    assert _tapped(e, "T2012", "bz", 0) is False


def test_pilot913_attack_trigger_declined(rules):
    """may を断れば捨てず、アンタップもしない。攻撃でタップしたままになる。"""
    e = setup(rules, {"bz": ["T2012"], "hand": ["T2013"],
                      "mana": ["T001"] * 2, "shield": ["T001"]},
              {"shield": ["T001"] * 5}, seed=913)
    st = {"attack_keys": ["attack:T2012:player"], "yes_no_answer": "no"}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert _defns(e, "hand", 0) == ["T2013"]
    assert _defns(e, "graveyard", 0) == []
    assert _tapped(e, "T2012", "bz", 0) is True


def test_pilot913_discard_offers_only_soul_sharing(rules):
    """捨てる選択肢に出るのはソウルを共有する手札だけ。ソウル無しは出ない。
    ask は mn==mx==候補数だと決定を出さないため、候補3体（T2013×2＋T2014）に
    して選択肢を観測する。"""
    e = setup(rules, {"bz": ["T2012"], "hand": ["T2013", "T2013", "T2014", "T2015"],
                      "mana": ["T001"] * 2, "shield": ["T001"]},
              {"shield": ["T001"] * 5}, seed=913)
    st = {"attack_keys": ["attack:T2012:player"]}
    record = []
    _drive(e, st, stop=lambda e_: _tapped(e_, "T2012", "bz", 0) is False
           and _defns(e_, "graveyard", 0) == ["T2013", "T2013"],
           record=record)
    assert _defns(e, "hand", 0) == ["T2014", "T2015"]
    assert _defns(e, "graveyard", 0) == ["T2013", "T2013"]
    picks = [d for d in record if d["kind"] == "choose_cards"
             and len(d["options"]) == 3]
    assert picks, "discard の choose が記録されていない"
    offered = sorted(o["key"].split(":")[1] for o in picks[0]["options"])
    assert offered == ["T2013", "T2013", "T2014"]
