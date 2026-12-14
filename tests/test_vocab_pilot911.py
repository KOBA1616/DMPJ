# -*- coding: utf-8 -*-
"""第911弾: 極限ファイナル革命（dm26rp2-dm001）— ドリフト、新規語彙なし。

選定（rejects 609件を再センサス。統合ブランチ、HEAD e07d7e1b 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
  hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
  outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、
  dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、aura_filter 1、outside_game_pack 1、outside_game_music 1。
  pure-1行592件、多重17件。
- 却下継続（再測定）: copy_abilities (2、期間つき付与と常在型の取得で非均一)、
  master_j_tornado (2、GR召喚3回を含むため範囲外）、king_cell (2、新カードタイプ＋
  合体召喚）、venue_reference (2、partial null・text 空でデータ欠落）、
  infinite_cost_power＋ignore_spell_effects (2、多重・partial null）、
  ore_evolution (1、物理ギミック）、look_replacement (1、見るイベント自体がエンジンに
  無い）、multicolor_mana_buso (1、ドラグハート条項を含むため範囲外）、
  soul_evolution (1、ソウル共有の進化照合は別機構）、enters_replacement (1、超次元条項
  を含むため範囲外）、wd_field (1、WDフィールドの反転機構）、double_power (1、第2条項
  が他カードのテキスト改変）、battle_power_external_count (1、実在のチャンネル登録者
  数）、extra_turn_restriction (1、セイバー対象が ??? でデータ欠落）、puzzle (1、
  □□□□ で文面欠落）、forbidden (1、禁断の封印・裏返し機構）、super_s_back (1、
  ドラグハート条項を含むため範囲外）、activate_when_can_attack (1、攻撃可時の起動＋
  攻撃対象の別機構）、holy_field_grant_unspecified (1、与える能力が文面に無い）、
  distinct_soul_count_condition (1、3種ソウル照合は別機構）、
  opponent_chooses_unused_mode (1、GR・サイキックを含むモーダルで範囲外）、
  ddd_conditional_grant (1、declare の静的付与＋未銀行条項が複数）、jigoku_henrei
  (1、「能力を使った時」の分岐）、wondouble (1、両面同時使用の新機構）、ninja_k (1、
  跳次元召喚を含むため範囲外）、win_replacement_grandchild (1、現実世界の関係）、
  discard_replacement_summon (1、捨て札置換の新イベント）、janken 系 (3)、
  real_world_weather_condition (1、現実条件）、sst_as_if_no_shield (1、partial
  null・text 空でデータ欠落）、janken_loss_replace＋battle_outcome_replace（多重、
  partial null）、dmex17-032（gap空、超次元装備で範囲外）。
- 選定: dm26rp2-dm001「烈しき切札 ドギラゴン逆」（pure 1: final_revolution_game_used、
  alias dm26rp2-dm001sec）。全条項が登録済みの確立形の合成で解けるドリフト。
  - 極限ファイナル革命の使用履歴: 登録済み dm24bd1-005／promoy15-075 と同形。
    if {not: {marked: {name: final_revolution, scope: game}}}＋効果先頭で
    op: mark {name: final_revolution, scope: game}。mark の scope: game は
    プレイヤーごとに鍵を分け（core.py _mark_key）、ターン開始で消えない。
  - ゲームに負けない: 既存 op no_lose {duration: until_next_own_turn_start}
    （第188弾。turn.py:1354 が次の自分のターンのはじめに ce を落とす）。
  - 相手のカードの効果で自分のクリーチャーは離れない: 既存 mod no_leave
    {by_opp: true}（defs 919行。バトルの破壊移動は by を持たないため
    combat.py:384/447 のバトル破壊は通る＝実測）。modify {duration:
    until_next_own_turn_start, dynamic: true} で全自クリーチャーへ（登録済み
    dm24bd1-005 の dynamic deny と同形。後から出たクリーチャーにも及ぶ）。
  - 革命チェンジ: 登録済み dm22rp1-tr2 と同形の declare＋swap（filter は
    {civs: [light, nature], power_ge: 8000}。power_ge は filter_match にある）。
  - ターン終了時のマナ＋召喚: may［山札の上2枚→マナ］＋move {zone: [hand, mana],
    count: 2, up_to: true, total_cost_le: 7} → bz reason: put（total_cost_le
    の直接 zone 選択は登録済み dm26ex3-003 と同形。zone の配列は defs 443行で
    許容。「出す」は move reason: put が多数派〔5件〕）。
  - マッハファイター: partial に銀行済み（modify allow attack_creature）。
- 見送り継続: dmrp16-km1 勝熱百覇 モモキングReVo（多重 2:
  ability_grant_to_hand＋kirifuda_revo）。kirifuda_revo はドリフト（via:
  kirifudash の誘発は登録済み dmrp16-020／s04／011 にある）。ability_grant_to_hand
  は本弾の対象外。手札のカードへの能力付与は現行エンジンでは届かない（abilities()
  の gain 適用は bz のカードだけ。_collect_triggers の手札発生源は
  zone_trigger_defs＝印刷能力だけが対象で、付与では拾われない。_gainable()／
  _active_grant_kinds() も bz・シールドだけを見る）。別途の最小エンジン修正要。

結論（ドリフト）:
- defs／schema／エンジン／Rust の変更なし。新規 state フィールドなし。
- proto T2000（dm001 形）／T2001（光・パワー8000攻撃者）／T2002（コスト2）／
  T2003（コスト5）／T2004（コスト8・合計超過対照）／T2005（相手破壊呪文）／
  T2006（パワー3000攻撃者）／T2007（闇2・マナ役）。次の番号: パイロット912／
  プロト T2008。
- テスト駆動の罠: declare キーはキーワード展開でずれる（blocker／triple_breaker
  の static 2件が前に来る見込み）。前方一致で拾うこと（第905・906・910弾の罠と
  同系）。total_cost_le の選択は1枚ずつ積み上げる（selectors.py）ため
  choose_cards は max 1 で繰り返し出る。pay_mana は選択肢1通りなら決定を出さない
  （core.py:1341）。ターン1にドローはない。
- 開き問題（先例と同じく要確認として記録）: 通常ファイナル革命（ターン単位 mark）
  をこのゲームの別ターンで使っていた場合、極限側のゲーム単位 mark には残らない
  ため照合できない。登録済み dm24bd1-005／promoy15-075 も同じ形で、相互作用は
  要確認のまま。本弾は確立形に従う。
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

TEXT_911 = ("革命チェンジ：光または自然の、パワー8000以上のクリーチャー\n"
            "ブロッカー\n"
            "マッハファイター\n"
            "T・ブレイカー\n"
            "自分のターンの終わりに、自分の山札の上から２枚をマナゾーンに置いてもよい。その後、コストの合計が７以下になるように、クリーチャーを２体まで自分の手札またはマナゾーンから出す。\n"
            "極限ファイナル革命：このクリーチャーが出た時、このゲーム中に自分が他の「ファイナル革命」を使っていなければ、次の自分のターンのはじめまで、自分はゲームに負けず、相手のカードの効果によって、自分のクリーチャーは離れない。")


def _declare():
    return {"kind": "declare", "zone": "hand",
            "when": {"event": "attack",
                     "subject": {"owner": "you",
                                 "filter": {"civs": ["light", "nature"],
                                            "power_ge": 8000}}},
            "effect": [{"op": "swap", "out": {"ref": "event.subject"},
                        "in": {"ref": "self"}}]}


def _mach():
    return {"kind": "trigger",
            "when": {"event": "move", "to": "bz", "subject": "self"},
            "effect": [{"op": "modify",
                        "select": {"ref": "self"},
                        "mod": {"allow": [{"action": "attack_creature",
                                           "other": {"tapped": False}}]},
                        "duration": "end_of_turn"}]}


def _turn_end():
    return {"kind": "trigger",
            "when": {"event": "turn_end"},
            "if": {"is_turn": "you"},
            "effect": [{"op": "may",
                        "body": [{"op": "move",
                                  "select": {"zone": "deck", "owner": "you",
                                             "from_top": 2, "count": 2},
                                  "to": "mana", "reason": "charge"}]},
                       {"op": "move",
                        "select": {"zone": ["hand", "mana"], "owner": "you",
                                   "filter": {"types": ["creature"]},
                                   "count": 2, "up_to": True,
                                   "total_cost_le": 7},
                        "to": "bz", "reason": "put"}]}


def _extreme():
    return {"kind": "trigger",
            "when": {"event": "move", "to": "bz", "subject": "self"},
            "if": {"not": {"marked": {"name": "final_revolution",
                                      "scope": "game"}}},
            "effect": [{"op": "mark", "name": "final_revolution",
                        "scope": "game"},
                       {"op": "no_lose",
                        "duration": "until_next_own_turn_start"},
                       {"op": "modify",
                        "select": {"zone": "bz", "owner": "you",
                                   "filter": {"types": ["creature"]},
                                   "count": "all"},
                        "mod": {"no_leave": {"by_opp": True}},
                        "duration": "until_next_own_turn_start",
                        "dynamic": True}]}


FORM_2000 = {
    "id": "T2000", "name": "試験・極限ファイナル革命型",
    "types": ["creature", "dream_creature"], "civs": ["light", "nature"],
    "cost": 8, "power": 15000,
    "races": ["エクスドリーマー", "メガ・コマンド・ドラゴン", "革命軍", "ハムカツ団"],
    "mana": 1, "keywords": ["blocker", "triple_breaker"], "text": TEXT_911,
    "abilities": [_declare(), _mach(), _turn_end(), _extreme()],
}


def _creature(did, name, civs, cost, power):
    return {"id": did, "name": name, "types": ["creature"], "civs": civs,
            "cost": cost, "power": power, "races": ["ドラゴン"], "mana": 1,
            "text": ""}


FORMS = {
    "T2000": FORM_2000,
    "T2001": _creature("T2001", "試験・革命チェンジ攻撃者型", ["light"], 5, 8000),
    "T2002": _creature("T2002", "試験・コスト２型", ["light"], 2, 2000),
    "T2003": _creature("T2003", "試験・コスト５型", ["nature"], 5, 5000),
    "T2004": _creature("T2004", "試験・コスト８型", ["fire"], 8, 8000),
    "T2005": {"id": "T2005", "name": "試験・破壊呪文型", "types": ["spell"],
              "civs": ["darkness"], "cost": 2,
              "text": "相手のクリーチャーを１体選び、破壊する。",
              "spell": [{"op": "destroy",
                         "select": {"zone": "bz", "owner": "opp",
                                    "filter": {"types": ["creature"]},
                                    "count": 1}}]},
    "T2006": _creature("T2006", "試験・攻撃者３型", ["fire"], 3, 3000),
    "T2007": _creature("T2007", "試験・闇２型", ["darkness"], 2, 2000),
}


def _cid(e, zone, p, defn):
    pool = e.bz_tops(p) if zone == "bz" else e.zlist(zone, p)
    return next(c for c in pool if e.cdef(c).id == defn)


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _no_lose_entries(e, player=None):
    return [ce for ce in e.s.continuous if "no_lose" in ce
            and (player is None or ce["no_lose"]["player"] == player)]


def _answer(e, d, st):
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k.startswith("declare"):
        want = st.get("declare_prefix")
        if want and not st.get("declared"):
            hit = [i for i, key in enumerate(keys) if key.startswith(want)]
            if hit:
                st["declared"] = True
                st["declare_key_seen"] = keys[hit[0]]
                e.answer([hit[0]])
                return
        e.answer([])
    elif k == "main":
        # play_specs: [{player, keys, times, turn?}]。未指定時は旧来の
        # play_keys / play_player / play_times から1件の spec を作る。
        played = st.setdefault("played_by_spec", [])
        specs = st.get("play_specs")
        if specs is None:
            specs = [{"player": st.get("play_player", 0),
                      "keys": st.get("play_keys", []),
                      "times": st.get("play_times",
                                      len(st.get("play_keys", [])))}]
        while len(played) < len(specs):
            played.append([])
        for i, spec in enumerate(specs):
            if d["player"] != spec.get("player", 0):
                continue
            if "turn" in spec and e.s.turn != spec["turn"]:
                continue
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
        e.answer([keys.index(st.get("may", "no"))])
    elif k == "choose_cards":
        want = st.get("pick_defns")
        if want:
            hit = [i for i, key in enumerate(keys)
                   if len(key.split(":")) >= 2 and key.split(":")[1] in want]
            e.answer(hit[:d.get("max", len(hit))])
        else:
            e.answer(list(range(d.get("min", 1))))
    elif k == "attack" and st.get("attack_keys"):
        keys_to_attack = st["attack_keys"]
        if st.get("attacked", 0) < len(keys_to_attack):
            want = keys_to_attack[st.get("attacked", 0)]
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

def test_pilot911_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot911_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot911_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_2000)))
    assert not errs, [str(e)[:200] for e in errs]


# ---------- 実挙動: 革命チェンジ ----------

def test_pilot911_declare_revolution_change(rules):
    """光・パワー8000の攻撃で宣言が提示され、入れ替わる。出た時誘発で
    ゲーム単位の mark が立ち、no_lose の ce が付く。"""
    e = setup(rules, {"bz": ["T2001"], "hand": ["T2000"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=911)
    st = {"declare_prefix": "declare:T2000:",
          "attack_keys": ["attack:T2001:player"]}
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 0) == ["T2000"]
           and e_.s.game_counters.get("final_revolution:0") == 1)
    assert st.get("declared")
    assert st.get("declare_key_seen", "").startswith("declare:T2000:")
    assert _defns(e, "bz", 0) == ["T2000"]
    assert _defns(e, "hand", 0) == ["T2001"]
    assert e.s.game_counters.get("final_revolution:0") == 1
    assert _no_lose_entries(e, 0)
    assert _no_lose_entries(e, 0)[0]["duration"] == "until_turn_start:0"


def test_pilot911_declare_not_offered_power_lt8000(rules):
    """パワー8000未満の攻撃では宣言は提示されない。"""
    e = setup(rules, {"bz": ["T2002"], "hand": ["T2000"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=911)
    rec = []
    st = {"attack_keys": ["attack:T2002:player"]}
    _drive(e, st, stop=lambda e_: len(e_.zlist("shield", 1)) == 0,
           record=rec)
    assert not any(key.startswith("declare:T2000:")
                   for d in rec for key in [o["key"] for o in d["options"]])
    assert _defns(e, "hand", 0) == ["T2000"]
    assert _defns(e, "bz", 0) == ["T2002"]


# ---------- 実挙動: 極限ファイナル革命の使用履歴 ----------

def test_pilot911_extreme_mark_game_once(rules):
    """1体目の出場で mark が立ち、2体目の出場では極限誘発が発火しない。
    ドリーム・クリーチャーは同名が場にある間は出せない（817.2）ため、
    1体目を相手の破壊呪文で除去してから2体目を出す。1体目の no_lose は
    ターン3のはじめに切れているので、2体目が誘発していれば ce が1件増える。
    mark は1のまま、no_lose の ce は0件のまま。ターン6のはじめまで進めて
    2体目の出場誘発が解決しきった後で判定する。"""
    e = setup(rules, {"hand": ["T2000", "T2000"],
                      "mana": ["T2002", "T2003"] + ["T001"] * 14,
                      "shield": ["T001"]},
              {"hand": ["T2005"], "mana": ["T2007", "T2007"],
               "shield": ["T001"]}, seed=911)
    st = {"play_specs": [
        {"player": 0, "keys": ["play:T2000"], "times": 2},
        {"player": 1, "keys": ["play:T2005"], "times": 1, "turn": 4}]}
    _drive(e, st, stop=lambda e_: e_.s.turn == 6)
    assert _defns(e, "bz", 0) == ["T2000"]
    assert _defns(e, "graveyard", 0) == ["T2000"]
    assert e.s.game_counters.get("final_revolution:0") == 1
    assert len(_no_lose_entries(e, 0)) == 0


# ---------- 実挙動: ゲームに負けない ----------

def test_pilot911_no_lose_until_next_own_turn(rules):
    """極限の防止は相手ターン中の直接攻撃を防ぎ、次の自分のターンのはじめに
    切れた後の攻撃は防がない（第188弾 test_spell_until_next_turn と同形）。"""
    e = setup(rules, {"hand": ["T2000"],
                      "mana": ["T2002"] + ["T001"] * 7, "shield": []},
              {"bz": ["T2006"], "shield": []}, seed=911)
    st = {"play_keys": ["play:T2000"], "play_times": 1,
          "attack_keys": ["attack:T2006:player", "attack:T2006:player"]}
    _drive(e, st, stop=lambda e_: bool(_no_lose_entries(e, 0)))
    assert _no_lose_entries(e, 0)[0]["duration"] == "until_turn_start:0"
    _drive(e, st, stop=lambda e_: st.get("attacked", 0) >= 1)
    assert e.s.result is None  # 相手ターン中の攻撃は防がれた
    _drive(e, st, stop=lambda e_: not _no_lose_entries(e, 0))
    assert _no_lose_entries(e, 0) == []  # 次の自分のターンのはじめに切れた
    _drive(e, st, stop=lambda e_: e.s.result is not None)
    assert e.s.result is not None and e.s.result["winner"] == 1


# ---------- 実挙動: ターン終了時のマナ＋召喚 ----------

def test_pilot911_turn_end_mana_and_summon(rules):
    """ターン終了時に山札の上2枚がマナへ行き、合計7以下のクリーチャー2体まで
    手札・マナから出る（T2002＋T2003＝7）。"""
    e = setup(rules, {"bz": ["T2000"], "hand": ["T2002", "T2003"],
                      "mana": ["T2001", "T2001"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=911)
    st = {"may": "yes", "pick_defns": ["T2002", "T2003"]}
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 0) == ["T2000", "T2002", "T2003"])
    assert _defns(e, "bz", 0) == ["T2000", "T2002", "T2003"]
    assert _defns(e, "hand", 0) == []
    assert _defns(e, "mana", 0) == ["T001", "T001", "T2001", "T2001"]


def test_pilot911_turn_end_over_budget_not_offered(rules):
    """合計7を超えるクリーチャー（コスト8の T2004）は召喚の選択肢に出ない。"""
    e = setup(rules, {"bz": ["T2000"], "hand": ["T2004"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=911)
    rec = []
    st = {"may": "yes"}
    _drive(e, st, stop=lambda e_: len(e_.zlist("mana", 0)) == 2,
           record=rec)
    assert _defns(e, "bz", 0) == ["T2000"]
    assert _defns(e, "hand", 0) == ["T2004"]
    assert len(e.zlist("mana", 0)) == 2
    assert not any(len(key.split(":")) >= 2 and key.split(":")[1] == "T2004"
                   for d in rec if d["kind"] == "choose_cards"
                   for key in [o["key"] for o in d["options"]])


# ---------- 実挙動: 相手のカードの効果で離れない ----------

def _extreme_setup(rules, p0_extra=None, p1_extra=None):
    p0 = {"bz": ["T2001"], "hand": ["T2000"], "shield": ["T001"]}
    p1 = {"hand": ["T2005"], "mana": ["T2007", "T2007"], "shield": ["T001"]}
    if p0_extra:
        p0.update(p0_extra)
    if p1_extra:
        p1.update(p1_extra)
    e = setup(rules, p0, p1, seed=911)
    st = {"declare_prefix": "declare:T2000:",
          "attack_keys": ["attack:T2001:player"],
          "play_keys": ["play:T2005"], "play_player": 1, "play_times": 1}
    return e, st


def test_pilot911_no_leave_blocks_opp_spell(rules):
    """極限が解決した後、相手の破壊呪文は自分のクリーチャーを動かせない。
    呪文自体は解決して墓地へ行く。"""
    e, st = _extreme_setup(rules)
    _drive(e, st, stop=lambda e_: _defns(e_, "graveyard", 1) == ["T2005"])
    assert _defns(e, "bz", 0) == ["T2000"]
    assert _defns(e, "graveyard", 1) == ["T2005"]
    # 停止判定が次のターンのドロー後に来るため、手札には filler が1枚増えている。
    assert "T2001" in _defns(e, "hand", 0)


def test_pilot911_no_leave_control_destroy(rules):
    """対照: 極限が無ければ相手の破壊呪文は通常どおり破壊する。"""
    e = setup(rules, {"bz": ["T2001"], "hand": ["T001"],
                      "shield": ["T001"]},
              {"hand": ["T2005"], "mana": ["T2007", "T2007"],
               "shield": ["T001"]}, seed=911)
    st = {"play_keys": ["play:T2005"], "play_player": 1, "play_times": 1}
    _drive(e, st, stop=lambda e_: _defns(e_, "graveyard", 0) == ["T2001"])
    assert _defns(e, "graveyard", 0) == ["T2001"]
    assert _defns(e, "graveyard", 1) == ["T2005"]


def test_pilot911_no_leave_battle_still_destroys(rules):
    """バトルによる破壊は防がない（バトルの移動は by を持たない）。T2002 が
    プレイヤーへ攻撃してタップされたところを、T2006 がバトルで破壊する。
    T2000 は場に残る。p1 のシールドは4枚（T2000 の T・ブレイカーで3枚、
    T2002 の攻撃で1枚割られる）。"""
    e = setup(rules, {"bz": ["T2001", "T2002"], "hand": ["T2000"],
                      "shield": ["T001"]},
              {"bz": ["T2006"], "shield": ["T001"] * 4}, seed=911)
    st = {"declare_prefix": "declare:T2000:",
          "attack_keys": ["attack:T2001:player", "attack:T2002:player",
                          "attack:T2006:T2002"]}
    _drive(e, st, stop=lambda e_: _defns(e_, "graveyard", 0) == ["T2002"])
    assert _defns(e, "graveyard", 0) == ["T2002"]
    assert _defns(e, "bz", 0) == ["T2000"]
