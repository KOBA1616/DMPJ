# -*- coding: utf-8 -*-
"""第912弾: 手札への能力付与 ability_grant_to_hand＋キリフダReVo
（dmrp16-km1 勝熱百覇 モモキングReVo）— 新規語彙なし、最小エンジン修正。

選定（rejects 608件を再センサス。統合ブランチ、HEAD 9aa31958 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
  hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
  outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、
  dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、aura_filter 1、outside_game_pack 1、outside_game_music 1。
  pure-1行592件、多重17件。
- 却下継続（第911弾の記録＋再確認）: copy_abilities (2、期間つき付与と常在型の
  取得で非均一）、master_j_tornado (2、GR召喚3回を含むため範囲外）、king_cell
  (2、新カードタイプ＋合体召喚）、venue_reference (2、partial null・text 空で
  データ欠落）、infinite_cost_power＋ignore_spell_effects (2、多重・partial
  null）、ore_evolution (1、物理ギミック）、look_replacement (1、見るイベント
  自体がエンジンに無い）、multicolor_mana_buso (1、ドラグハート条項を含むため
  範囲外）、soul_evolution (1、ソウル共有の進化照合は別機構）、enters_replacement
  (1、超次元条項を含むため範囲外）、wd_field (1、WDフィールドの反転機構）、
  super_s_back (1、ドラグハート条項を含むため範囲外）、extra_turn_restriction
  (1、セイバー対象が ??? でデータ欠落）、puzzle (1、□□□□ で文面欠落）、
  forbidden (1、禁断の封印・裏返し機構）、seal_protection＋hyperdimensional_zone
  （多重・超次元つき）、grant_mugen_climb＋saver_race_grant（多重）、
  dmex17-032（gap空、ドラグハート装備で範囲外）。
- 選定: dmrp16-km1「勝熱百覇 モモキングReVo」（多重 2: ability_grant_to_hand＋
  kirifuda_revo）。第911弾で「ability_grant_to_hand は手札に届かない」と
  実測された残件。kirifuda_revo はドリフト（via: kirifudash の誘発は登録済み
  dmrp16-020／s04／011 にある。partial の注記「play_self は alt/via を付け
  ない」は第900弾で stale）。

設計（最小エンジン修正、2点）:
- abilities()（core.py）: mod.gain の適用は bz のカードだけだった。第912弾で
  手札のカードにも広げる。バトルゾーンの常在型が affects: {zone: hand}＋
  mod.gain で手札のカードに能力を与える。適用判定は chars 計算と揃える
  （_subject_match＋static if）。継続的効果（ce）の gain は _ce_applies が
  既にゾーンを見るため同じ分岐で扱う。付与能力は負の添字（-1, -2, ...）で
  返す（bz の gain と同じ作法。pending_ability は inline の能力そのものを
  使う）。kind == "static" の時は従来どおり gain を見ない。
- _collect_triggers()（events.py）: 手札の発生源は zone_trigger_defs＝印刷
  能力だけが対象で、付与では拾われなかった。_gainable() が真の時、手札の
  カードも発生源に加える（重複は除く）。付与の有無は abilities() が決め、
  種別は Phase 9 の active_kinds が絞る（_active_grant_kinds は bz・
  シールドの常在型の gain payload を見るため、キリフダッシュの attack_end
  は拾われる）。
- defs／schema の変更なし（mod.gain は57件の登録済み使用があり、affects
  zone: hand も dmrp16-s04 のコスト軽減で登録済み）。新規 state フィールド
  なし、Rust は従来どおり stale。
- 付与する能力はキリフダッシュ [fn02] の確立形（zone: hand の attack_end
  誘発＋may＋play_self {cost: 2, civs: [fire, nature], via: kirifudash}）。
  キリフダReVo は dmrp16-020 と同形の when {event: move, to: bz, subject:
  self, via: kirifudash} の誘発。効果は「山札の上2枚→マナ（charge、
  tapped。dmrp16-011 と同形）」「マナから3枚まで手札へ（reason: return、
  dm26sd1-q006 と同形）」「マナをすべてアンタップ（dm26ex3-dcr012 と
  同形）」。
- 範囲外として記録: _replacement の手札発生源は印刷の zone: hand 置換だけ
  が対象のため、付与された replace 能力は手札のカードには届かない（本弾
  の付与は trigger のため対象外。同じ源流の別件として記録）。

結論（新規語彙なし、最小エンジン修正）:
- proto T2008（km1 形）／T2009（チーム切札バニラ）／T2010（非チーム切札
  バニラ）／T2011（攻撃者）。次の番号: パイロット913／プロト T2012。
- テスト駆動の罠: 多色の play_self 支払いには各文明のマナが1枚以上要る
  （[fn02] は火1＋自然1、[fn08] は火4＋自然4。第909弾の罠と同系）。
  pay_mana は選択肢1通りなら決定を出さない（core.py:1341）ため支払いは
  タップ枚数で確かめること。ターン1にドローはない。マナ→手札の choose
  は up_to のため min が 0 になることがあり、最大枚数を選ぶ指定が要る。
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

TEXT_KM1 = ("キリフダッシュ [fn08]（自分のクリーチャーの攻撃の終わりに、そのクリーチャーがその攻撃中にシールドをブレイクしていれば、このクリーチャーを [fn08]支払って召喚してもよい）\n"
            "スピードアタッカー\n"
            "W・ブレイカー\n"
            "自分の手札にあるチーム切札すべてに「キリフダッシュ [fn02]」を与える。\n"
            "キリフダReVo：このクリーチャーが「キリフダッシュ」能力によってバトルゾーンに出た時、自分の山札の上から２枚をマナゾーンに置き、自分のマナゾーンから３枚まで手札に戻し、その後、自分のマナゾーンのカードをすべてアンタップする。")


def _kirifudash(cost):
    return {"kind": "trigger", "zone": "hand", "optional": True,
            "when": {"event": "attack_end", "broke": True,
                     "subject": {"owner": "you"}},
            "effect": [{"op": "may",
                        "body": [{"op": "play_self", "cost": cost,
                                  "civs": ["fire", "nature"],
                                  "via": "kirifudash"}]}]}


def _grant_static():
    return {"kind": "static",
            "affects": {"owner": "you", "zone": "hand",
                        "filter": {"types": ["creature"],
                                   "race_has": "チーム切札"}},
            "mod": {"gain": [_kirifudash(2)]}}


def _revo():
    return {"kind": "trigger",
            "when": {"event": "move", "to": "bz", "subject": "self",
                     "via": "kirifudash"},
            "effect": [
                {"op": "move",
                 "select": {"zone": "deck", "owner": "you",
                            "from_top": 2, "count": 2},
                 "to": "mana", "reason": "charge", "tapped": True},
                {"op": "move", "reason": "return",
                 "select": {"zone": "mana", "owner": "you",
                            "count": 3, "up_to": True},
                 "to": "hand"},
                {"op": "untap",
                 "select": {"zone": "mana", "owner": "you",
                            "count": "all"}}]}


def _creature(did, name, civs, cost, power, races):
    return {"id": did, "name": name, "types": ["creature"], "civs": civs,
            "cost": cost, "power": power, "races": races, "mana": 1,
            "text": ""}


FORM_2008 = {
    "id": "T2008", "name": "試験・モモキングReVo型",
    "types": ["creature"], "civs": ["fire", "nature"],
    "cost": 7, "power": 11000,
    "races": ["ヒーロー・ドラゴン", "ジョーカーズ", "チーム切札"],
    "mana": 1, "keywords": ["speed_attacker", "double_breaker"],
    "text": TEXT_KM1,
    "abilities": [_kirifudash(8), _grant_static(), _revo()],
}

FORMS = {
    "T2008": FORM_2008,
    "T2009": _creature("T2009", "試験・チーム切札バニラ型", ["fire"], 2, 2000,
                       ["ジョーカーズ", "チーム切札"]),
    "T2010": _creature("T2010", "試験・非チーム切札バニラ型", ["fire"], 2, 2000,
                       ["ジョーカーズ"]),
    "T2011": _creature("T2011", "試験・攻撃者型", ["fire"], 3, 5000,
                       ["ドラゴン"]),
}


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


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
    elif k == "pay_mana":
        e.answer([0])
    elif k == "yes_no":
        st["yes_no_seen"] = st.get("yes_no_seen", 0) + 1
        e.answer([keys.index("yes")])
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

def test_pilot912_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot912_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot912_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_2008)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot912_bad_gain_via_rejected():
    bad = copy.deepcopy(FORM_2008)
    bad["abilities"][1]["mod"]["gain"][0]["effect"][0]["body"][0]["via"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動: 手札へのキリフダッシュ付与 ----------

def test_pilot912_granted_kirifudash_fires(rules):
    """km1 が場にいれば、手札のチーム切札は付与された [fn02] で出られる。
    火1＋自然1の2マナだけがタップされる。"""
    e = setup(rules, {"bz": ["T2011", "T2008"], "hand": ["T2009"],
                      "mana": ["T2010", "T001"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=912)
    st = {"attack_keys": ["attack:T2011:player"]}
    _drive(e, st, stop=lambda e_: "T2009" in _defns(e_, "bz", 0))
    assert _defns(e, "bz", 0) == ["T2008", "T2009", "T2011"]
    assert _defns(e, "hand", 0) == []
    assert _tapped_mana(e, 0) == 2


def test_pilot912_granted_kirifudash_absent_without_source(rules):
    """km1 が場にいなければ、手札のチーム切札にキリフダッシュは付与されない。"""
    e = setup(rules, {"bz": ["T2011"], "hand": ["T2009"],
                      "mana": ["T2010", "T001"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=912)
    st = {"attack_keys": ["attack:T2011:player"]}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert _defns(e, "hand", 0) == ["T2009"]
    assert _tapped_mana(e, 0) == 0


def test_pilot912_grant_only_team_kirifuda(rules):
    """付与はチーム切札だけ。種族が違う手札のクリーチャーには届かない。"""
    e = setup(rules, {"bz": ["T2011", "T2008"], "hand": ["T2010"],
                      "mana": ["T2010", "T001"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=912)
    st = {"attack_keys": ["attack:T2011:player"]}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert _defns(e, "hand", 0) == ["T2010"]
    assert _tapped_mana(e, 0) == 0


def test_pilot912_printed_kirifudash_only(rules):
    """km1 自身が手札にある時、付与元が無ければ印刷の [fn08] だけで出る。
    出場でキリフダReVo も誘発するため、停止時点ではチャージ分まで解決済み:
    支払い8＋チャージ2＝10枚がタップされている（[fn02] なら 2＋2＝4枚）。"""
    e = setup(rules, {"bz": ["T2011"], "hand": ["T2008"],
                      "mana": ["T2010"] * 4 + ["T001"] * 4,
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=912)
    st = {"attack_keys": ["attack:T2011:player"]}
    _drive(e, st, stop=lambda e_: "T2008" in _defns(e_, "bz", 0))
    assert _defns(e, "bz", 0) == ["T2008", "T2011"]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 18
    assert len(e.zlist("mana", 0)) == 10
    assert _tapped_mana(e, 0) == 10


# ---------- 実挙動: キリフダReVo ----------

def test_pilot912_revo_fires_on_kirifudash_entry(rules):
    """キリフダッシュで出た km1 はキリフダReVo で山札の上2枚をマナに置き、
    マナから3枚を手札に戻し、残りのマナをすべてアンタップする。"""
    e = setup(rules, {"bz": ["T2011"], "hand": ["T2008"],
                      "mana": ["T2010"] * 4 + ["T001"] * 4,
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=912)
    st = {"attack_keys": ["attack:T2011:player"], "choose_max": True}
    _drive(e, st, stop=lambda e_: "T2008" in _defns(e_, "bz", 0)
           and len(e_.zlist("deck", 0)) == 18
           and len(e_.zlist("mana", 0)) == 7
           and len(e_.zlist("hand", 0)) == 3
           and _tapped_mana(e_, 0) == 0)
    assert _defns(e, "bz", 0) == ["T2008", "T2011"]
    assert len(e.zlist("deck", 0)) == 18
    assert len(e.zlist("mana", 0)) == 7
    assert _tapped_mana(e, 0) == 0
    assert len(e.zlist("hand", 0)) == 3


def test_pilot912_revo_not_on_normal_summon(rules):
    """通常召喚で出た km1 はキリフダReVo を誘発しない。山札は減らない。"""
    e = setup(rules, {"hand": ["T2008"],
                      "mana": ["T2010"] * 4 + ["T001"] * 3,
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=912)
    st = {"play_keys": ["play:T2008"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2008" in _defns(e_, "bz", 0))
    assert _defns(e, "bz", 0) == ["T2008"]
    assert len(e.zlist("deck", 0)) == 20
    assert len(e.zlist("mana", 0)) == 7
    assert _tapped_mana(e, 0) == 7
    assert _defns(e, "hand", 0) == []
