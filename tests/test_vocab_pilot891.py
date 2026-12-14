# -*- coding: utf-8 -*-
"""第891弾: attack_target_choice（相手の攻撃の攻撃先を防御側が選ぶ）— 新規語彙。

選定（rejects 632件を再センサス。統合ブランチ、HEAD cfc630f2 基点）:
- 大半は範囲外: gr_summon 150、aura 109、hyperdimensional_zone 106(+7)、
  dragheart 45、hyperdimensional_summon 42、psychic_filter 27、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional
  2(+1)、dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、dragheart_from_hyperspatial 1、aura_filter 1、
  outside_game_pack 1、outside_game_music 1。
- victory_icon_filter / climax_dorongo は rejects から消滅済み。
- copy_abilities (2): 非均一（期間つき付与と常在型の取得）で見送り継続。
- master_j_tornado (2): 同一カード2行だが GR召喚3回を含むため範囲外で見送り。
- rarity_filter (2) / illustrator_filter (1): rarity / illustrator は
  converted に無く、実行時カードに載せるにはデータ模型の追加が要るため見送り。
- copy_creature (2) + copy_become (1): 「選んだクリーチャーになる」は特性コピー
  の新機構で、最小語彙ではないため見送り。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- venue_reference (2): partial null・text 空でデータ欠落のため見送り。
- infinite_cost_power + ignore_spell_effects (2行、多重): partial null・名前無しで
  ムゲンクライムと無視条項の複合のため見送り。
- ore_evolution (1): 物理ギミックで再現不可のため見送り。
- look_replacement (1): 見るイベント自体がエンジンに無く見送り。
- multicolor_mana_buso (1): ドラグハート条項を含むため範囲外で見送り。
- soul_evolution (1): ソウル共有の進化照合は別機構のため見送り。
- mugon_gate_period (1): 代替コスト＋多ゾーン参照で重いため見送り。
- trigger_negation (1): 誘発の打ち消しは収集時諮問の新設が要るため見送り。
  解決時の cancel では、エンジンがターン側の誘発を先に解決するため相手ターン
  の召喚時に間に合わない（h_resolve_pending は active 優先）。収集時は決定を
  尋ねられない（double_ask の先例）ため、別途設計判断が要る。
- shield_deck_swap (1): ゾーン交換の新 op が要るため見送り。
- enters_replacement (1) / master_gods (1): 超次元・GR条項を含むため範囲外。
- cast_via_named (1): 唱え元の追跡が要るため見送り（後続候補）。
- attack_target_choice (1) を選択。dm25ex2-004「水神 ミヅハノメノカミ」
  （alias dm25ex2-chog03）。第889・890弾は「攻撃宣言の対象選択を相手側へ
  移すエンジン手術で重い」と見送ったが再測定で覆る：st_attack の分割は
  _attack_options の再利用で収まる（phase 1 は攻撃者のクリーチャー選択のみ、
  phase 2 は防御側の対象選択。状態は turn_counters の atc_cid に置く（ターンタスクは
  形検査があるため置けない。turn_counters はターン開始時にリセットされる））。新規 state フィールドなし。

結論（新規語彙）:
- mod `attack_target_choice: true`（static {affects: self}）。
  防御側のバトルゾーンにこの常在型を持つクリーチャーがいれば、相手の攻撃
  宣言は2段階になる：攻撃者が攻撃するクリーチャーを選び、防御側が攻撃先
  （プレイヤー／タップ状態のクリーチャー）を選ぶ。対象の合法性は
  _attack_options の再利用で taunt・召喚酔い・攻撃コストをそのまま受ける。
- defs の MOD_KEYS＋検証（true のみ）、schema 再生成（差分1行）。
  Rust は従来どおり stale（Rust st_attack は taunt/activate/cost を持たない
  簡易ミラーで、Python 側の変更は verified hash で Rust を自動無効化する）。
- proto T1900（常在型のみの試験体）/T1901（攻撃者）。
  次の番号: パイロット892 / プロト T1902。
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

TEXT_1900 = "相手のクリーチャーが攻撃するなら、その攻撃先は自分が選ぶ。（第891弾）"

FORM_1900 = {
    "id": "T1900", "name": "試験・水神ミヅハノメノカミ型",
    "types": ["creature"], "civs": ["water"],
    "cost": 5, "power": 8000, "races": ["ミズガミ"],
    "text": TEXT_1900,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"attack_target_choice": True}},
    ],
}

FORM_1901 = {
    "id": "T1901", "name": "試験・攻撃者型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 2, "power": 3000, "races": ["テスト"],
    "text": "",
}


def _setup(rules, with_static=True):
    """p0 の T1901（攻撃者）vs p1 の T1900（常在型）＋タップ状態の T001。
    どちらもバトルゾーンに置かれ召喚酔いは無い。"""
    p1_bz = ["T1900", "T001"] if with_static else ["T001"]
    e = setup(rules, {"bz": ["T1901"]}, {"bz": p1_bz}, seed=891)
    tgt = next(c for c in e.s.zones["bz"][0]
               if e.s.cards[c].defn == "T001" and e.s.cards[c].controller == 1)
    e.s.mut_card(tgt).tapped = True
    return e


def _to_attack(e):
    """p0 の attack 決定まで進める。charge / main は pass する。"""
    for _ in range(300):
        d = e.advance()
        assert d is not None, "game ended before attack"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            return d, keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no attack decision")


def _after_attack(e):
    """攻撃が解決するまで進める。攻撃ステップが続く場合（再攻撃できる
    クリーチャーが残っている場合）は次の p0 の attack 決定で止め、
    攻撃ステップが終わった場合は相手ターンの最初の決定で止める。
    どちらも攻撃の解決後で、攻撃者はまだタップされたままである。
    （ask は選択肢が1つだけなら決定を出さず自動回答するため、
    攻撃できるクリーチャーが無くなると attack 決定は出ずに
    ステップが終わる＝次のターンの charge 諮問まで進む）"""
    for _ in range(600):
        d = e.advance()
        assert d is not None, "game ended after attack"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            return d, keys
        if e.s.active != 0 or e.s.step != "attack":
            return d, keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no decision after attack")


def _zone_defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _bz(e, p):
    return [(e.s.cards[c].defn, e.s.cards[c].tapped)
            for c in e.s.zones["bz"][0] if e.s.cards[c].controller == p]


# ---------- 形 ----------

def test_pilot891_proto_form():
    assert {k: v for k, v in find(PROTO, "T1900").items()
            if k != "source"} == FORM_1900
    assert {k: v for k, v in find(PROTO, "T1901").items()
            if k != "source"} == FORM_1901


def test_pilot891_parse():
    assert parse_card(copy.deepcopy(FORM_1900), TABLES) is not None
    assert parse_card(copy.deepcopy(FORM_1901), TABLES) is not None


def test_pilot891_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1900)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot891_mod_must_be_true():
    bad = copy.deepcopy(FORM_1900)
    bad["abilities"][0]["mod"] = {"attack_target_choice": False}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot891_defender_chooses_creature(rules):
    """防御側がタップ状態の T001 を攻撃先に選ぶ。T1901(3000) が T001(2000)
    をバトルで破壊し、T1901 はタップして残る。phase 1 では攻撃者に
    対象の選択肢が出ないこと、phase 2 が防御側への attack_target 諮問
    であることを確認する。"""
    e = _setup(rules)
    _, keys = _to_attack(e)
    assert "attack:T1901:target" in keys
    assert "attack:T1901:player" not in keys
    assert not any(k.startswith("attack:T1901:T") for k in keys)
    e.answer([keys.index("attack:T1901:target")])
    d = e.advance()
    assert d is not None and d["kind"] == "attack_target" and d["player"] == 1, d
    keys = [o["key"] for o in d["options"]]
    assert keys == ["attack:T1901:player", "attack:T1901:T001"]
    e.answer([keys.index("attack:T1901:T001")])
    _after_attack(e)
    assert _zone_defns(e, "graveyard", 1) == ["T001"]
    assert _bz(e, 0) == [("T1901", True)]
    assert _bz(e, 1) == [("T1900", False)]


def test_pilot891_defender_chooses_player(rules):
    """防御側がプレイヤーを攻撃先に選ぶ。シールドが1枚ブレイクされ、
    T1901 はタップして残る。"""
    e = _setup(rules)
    _, keys = _to_attack(e)
    e.answer([keys.index("attack:T1901:target")])
    d = e.advance()
    assert d is not None and d["kind"] == "attack_target" and d["player"] == 1, d
    keys = [o["key"] for o in d["options"]]
    e.answer([keys.index("attack:T1901:player")])
    _after_attack(e)
    assert len(e.zlist("shield", 1)) == 4
    # 壊れたシールド1枚＋相手ターンのドロー1枚（どちらも filler の T001）
    assert _zone_defns(e, "hand", 1) == ["T001", "T001"]
    assert _bz(e, 0) == [("T1901", True)]


def test_pilot891_control_no_static(rules):
    """常在型が無ければ従来どおり攻撃者が対象を直接選ぶ。
    attack_target 諮問は出ない。"""
    e = _setup(rules, with_static=False)
    _, keys = _to_attack(e)
    assert "attack:T1901:player" in keys
    assert "attack:T1901:T001" in keys
    assert "attack:T1901:target" not in keys
    e.answer([keys.index("attack:T1901:player")])
    _after_attack(e)
    assert len(e.zlist("shield", 1)) == 4
    assert _bz(e, 0) == [("T1901", True)]


def test_pilot891_defender_passes_after_attack(rules):
    """攻撃後に atc_cid が残らない。次の自分のターンに T1901 は
    アンタップされ、常在型が残っていても phase 1 から再び攻撃できる。"""
    e = _setup(rules)
    _, keys = _to_attack(e)
    e.answer([keys.index("attack:T1901:target")])
    d = e.advance()
    keys = [o["key"] for o in d["options"]]
    e.answer([keys.index("attack:T1901:player")])
    _after_attack(e)
    assert e.s.turn_counters.get("atc_cid") is None
    assert e.s.active == 1  # 相手ターンに入った
    for _ in range(600):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            assert "attack:T1901:target" in keys
            return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no p0 attack decision next turn")
