# -*- coding: utf-8 -*-
"""第910弾: S革命チェンジ＋表向きシールド裏返し（dm26ex2-spr002）— ドリフト、新規語彙なし。

選定（rejects 611件を再センサス。統合ブランチ、HEAD 50c09ae1 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
  hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
  outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、
  dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、aura_filter 1、outside_game_pack 1、outside_game_music 1。
  pure-1行595件、多重18件、gap空1件。
- 却下継続（再測定）: copy_abilities (2、期間つき付与と常在型の取得で非均一。
  dmr03-008 は q 能力が不明でデータ欠落）、master_j_tornado (2、GR召喚3回を含むため
  範囲外）、king_cell (2、新カードタイプ＋合体召喚）、venue_reference (2、partial
  null・text 空でデータ欠落）、infinite_cost_power＋ignore_spell_effects (2、多重・
  partial null）、ore_evolution (1、物理ギミック）、look_replacement (1、見る
  イベント自体がエンジンに無い）、multicolor_mana_buso (1、ドラグハート条項を含むため
  範囲外）、soul_evolution (1、ソウル共有の進化照合は別機構）、enters_replacement (1、
  超次元条項を含むため範囲外）、wd_field (1、WDフィールドの反転機構）、double_power
  (1、第2条項が他カードのテキスト改変）、battle_power_external_count (1、実在の
  チャンネル登録者数）、extra_turn_restriction (1、セイバー対象が ??? でデータ欠落）、
  puzzle (1、□□□□ で文面欠落）、forbidden (1、禁断の封印・裏返し機構）、
  super_s_back (1、ドラグハート条項を含むため範囲外）、activate_when_can_attack (1、
  攻撃可時の起動＋攻撃対象の別機構）、holy_field_grant_unspecified (1、与える能力が
  文面に無い）、distinct_soul_count_condition (1、3種ソウル照合は別機構）、
  opponent_chooses_unused_mode (1、GR・サイキックを含むモーダルで範囲外）、
  ddd_conditional_grant (1、declare の静的付与＋未銀行条項が複数）、jigoku_henrei (1、
  「能力を使った時」の分岐）、wondouble (1、両面同時使用の新機構）、ninja_k (1、
  跳次元召喚を含むため範囲外）、win_replacement_grandchild (1、現実世界の関係）、
  discard_replacement_summon (1、捨て札置換の新イベント）、final_revolution_game_used
  (1、複合で重い。見送り継続）、janken 系 (3)、real_world_weather_condition (1、現実条件）、
  sst_as_if_no_shield (1、partial null・text 空でデータ欠落）、
  janken_loss_replace＋battle_outcome_replace (多重、partial null）、
  dmex17-032 (gap空、超次元装備で範囲外）。
- 選定: dm26ex2-spr002「世界竜皇 ボルシャック・ヒカリスマ」（多重 2:
  revolution_change_from_shield＋face_down_shield、alias dm26ex2-sprsec002／
  dm26ex2-sprsec002cho）。両ギャップとも登録済みの逐語先例で解けるドリフト。
  - revolution_change_from_shield: 登録済み dm26ex2-014（同 DM26EX2、同 S革命チェンジ
    文面）が手札 declare＋シールド declare の2件を持つ。declare 収集（combat.py
    _declarable）は hand／mana／graveyard／bz／shield／deck の全ゾーンを走査し、
    shield は face_up のものだけを拾う。swap は swap_in で via: revolution_change
    を刻む（interpreter.py:138）。
  - face_down_shield: 第892弾の execute 置換形（登録済み dm25ex1-secchosp4 と同じ
    「相手がクリーチャーではないカードを実行する時」文面、subject filter は
    {not_types: [creature]}）＋登録済み dm26ex2-014 の flip_face_down op（第871弾）。
    instead は [flip_face_down（表向きシールド1枚を選択）, move event.subject →
    graveyard]。dm26ex2-014 と同じく if: {exists: {zone: shield, face_up}} の
    ガードを付ける（裏向きにする対象が無ければ諮問しない）。
  - 副次的な覆し: dmrp16-km1 の partial 注記「play_self は alt/via を付けない」は誤り。
    キリフダッシュは PlayTask に via: kirifudash を載せ（第900弾）、出場 move に
    via が載る（turn.py:2317）。登録済み dmrp16-s04／dmrp16-020／dmrp16-011 が
    via: kirifudash の誘発を持つ。kirifuda_revo はドリフトで書ける（dmrp16-km1
    は ability_grant_to_hand が残るため本弾の対象外）。

結論（ドリフト）:
- defs／schema／エンジン／Rust の変更なし。新規 state フィールドなし。
- proto T1997（spr002 形）／T1998（コスト5アーマード攻撃者）／T1999（コスト4
  アーマード攻撃者）。T003（知識の泉・ドロー2呪文）と T001（ダミー）は既存プロトを再利用。
  次の番号: パイロット911 / プロト T2000。
- テスト駆動の罠: declare キーもキーワード展開でずれる。読み込み後の能力一覧は
  [static, static, declare:hand, declare:shield, trigger, trigger, replace] のため
  手札宣言は declare:T1997:2、シールド宣言は declare:T1997:3（raw の 0/1 ではない）。
  置換も同様に replace:T1997:6 になる見込みで、前方一致で拾うこと（第905・906弾の
  罠と同系）。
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

TEXT_910 = ("S革命チェンジ：コスト５以上のアーマード（自分の指定のクリーチャーが攻撃する時、そのクリーチャーと、手札または表向きでシールドゾーンにあるこのクリーチャーを入れ替えてもよい）\n"
            "スピードアタッカー　T・ブレイカー\n"
            "このクリーチャーが「革命チェンジ」によって出た時または攻撃する時、自分の山札の上から２枚を見る。その中から１枚を表向きでシールド化し、もう１枚を手札に加える。\n"
            "相手がクリーチャーではないカードを実行する時、かわりに自分のシールドゾーンにある表向きのカードを１枚裏向きにし、その実行するカードを持ち主の墓地に置いてもよい。（こうして墓地に置かれたカードは実行したことにならない）")


def _declare(zone):
    return {"kind": "declare", "zone": zone,
            "when": {"event": "attack",
                     "subject": {"owner": "you",
                                 "filter": {"cost_ge": 5, "race_has": "アーマード"}}},
            "effect": [{"op": "swap", "out": {"ref": "event.subject"},
                        "in": {"ref": "self"}}]}


def _look():
    return [{"op": "choose",
             "select": {"zone": "deck", "owner": "you", "from_top": 2,
                        "look": True, "count": "all"},
             "as": "pile"},
            {"op": "choose", "select": {"ref": "pile", "count": 1}, "as": "picked"},
            {"op": "move", "select": {"ref": "picked"}, "to": "shield",
             "reason": "put", "face_up": True},
            {"op": "move", "select": {"ref": "pile", "count": "all"},
             "to": "hand", "reason": "put"}]


REPLACE_910 = {
    "kind": "replace", "optional": True,
    "when": {"event": "execute", "player": "opp",
             "subject": {"filter": {"not_types": ["creature"]}}},
    "if": {"exists": {"zone": "shield", "owner": "you",
                      "filter": {"face_up": True}}},
    "instead": [
        {"op": "flip_face_down",
         "select": {"zone": "shield", "owner": "you",
                    "filter": {"face_up": True}, "count": 1}},
        {"op": "move", "select": {"ref": "event.subject"},
         "to": "graveyard", "reason": "put"},
    ],
}

FORM_1997 = {
    "id": "T1997", "name": "試験・S革命チェンジ型",
    "types": ["creature"], "civs": ["light", "water", "fire"],
    "cost": 8, "power": 12500, "races": ["アーマード・ドラゴン"], "mana": 1,
    "text": TEXT_910,
    "keywords": ["speed_attacker", "triple_breaker"],
    "abilities": [
        _declare("hand"),
        _declare("shield"),
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self",
                  "via": "revolution_change"},
         "effect": _look()},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": _look()},
        copy.deepcopy(REPLACE_910),
    ],
}

FORM_1998 = {
    "id": "T1998", "name": "試験・アーマード攻撃者型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 5, "power": 5000, "races": ["アーマード・ドラゴン"], "mana": 1,
    "text": "",
}

FORM_1999 = {
    "id": "T1999", "name": "試験・アーマード４型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 4000, "races": ["アーマード・ドラゴン"], "mana": 1,
    "text": "",
}

FORMS = {"T1997": FORM_1997, "T1998": FORM_1998, "T1999": FORM_1999}


def _cid(e, zone, p, defn):
    pool = e.bz_tops(p) if zone == "bz" else e.zlist(zone, p)
    return next(c for c in pool if e.cdef(c).id == defn)


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _face_ups(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].face_up)


def _answer(e, d, st):
    """第149弾の _answer と同形。declare は declare_* 決定で、無ければ [] で断る。"""
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k.startswith("declare"):
        if st.get("declare_key") and st["declare_key"] in keys \
                and not st.get("declared"):
            st["declared"] = True
            e.answer([keys.index(st["declare_key"])])
        else:
            e.answer([])
    elif k == "main" and st.get("play_key") \
            and d["player"] == st.get("play_player", 0) \
            and st["play_key"] in keys and not st.get("played"):
        st["played"] = True
        e.answer([keys.index(st["play_key"])])
    elif k == "pay_mana":
        e.answer([0])
    elif k == "choose_replacement":
        rk = st.get("replace_key")
        assert rk is not None, f"unexpected choose_replacement: {keys}"
        if rk == "decline":
            e.answer([keys.index("decline")])
        else:
            hit = [i for i, key in enumerate(keys)
                   if key.startswith("replace:T1997:")]
            assert hit, keys
            st["replace_key_seen"] = keys[hit[0]]
            e.answer([hit[0]])
    elif k == "choose_cards":
        e.answer(list(range(d.get("min", 1))))
    elif k == "attack" and st.get("attack_key") and not st.get("attacked"):
        if st["attack_key"] in keys:
            st["attacked"] = True
            e.answer([keys.index(st["attack_key"])])
        else:
            e.answer([keys.index("pass")])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, record=None, maxn=500):
    for _ in range(maxn):
        if stop and stop(e):
            return
        d = e.advance()
        if d is None:
            return
        if record is not None:
            record.append(d)
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


# ---------- 形 ----------

def test_pilot910_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot910_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot910_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1997)))
    assert not errs, [str(e)[:200] for e in errs]


# ---------- 実挙動: S革命チェンジ ----------

def test_pilot910_declare_from_hand(rules):
    """手札からの宣言で入れ替わり、via 誘発の見る処理が走る（シールド＋1表向き、手札＋1）。"""
    e = setup(rules, {"bz": ["T1998"], "hand": ["T1997"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=910)
    e.s.cards[_cid(e, "bz", 0, "T1998")].entered_turn = -1
    n_sh0 = len(e.zlist("shield", 0))
    st = {"declare_key": "declare:T1997:2",
          "attack_key": "attack:T1998:player"}
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 0) == ["T1997"]
           and _defns(e_, "hand", 0) == ["T001", "T1998"]
           and len(e_.zlist("shield", 0)) == n_sh0 + 1)
    assert st.get("declared")
    assert _defns(e, "bz", 0) == ["T1997"]
    assert _defns(e, "hand", 0) == ["T001", "T1998"]
    assert len(e.zlist("shield", 0)) == n_sh0 + 1
    assert _face_ups(e, "shield", 0) == ["T001"]


def test_pilot910_declare_from_shield(rules):
    """表向きシールドからの宣言で入れ替わり、via 誘発の見る処理が走る。"""
    e = setup(rules, {"bz": ["T1998"], "shield": ["T1997"]},
              {"shield": ["T001"]}, seed=910)
    e.s.cards[_cid(e, "bz", 0, "T1998")].entered_turn = -1
    e.s.mut_card(_cid(e, "shield", 0, "T1997")).face_up = True
    st = {"declare_key": "declare:T1997:3",
          "attack_key": "attack:T1998:player"}
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 0) == ["T1997"]
           and _defns(e_, "hand", 0) == ["T001", "T1998"]
           and len(e_.zlist("shield", 0)) == 1)
    assert st.get("declared")
    assert _defns(e, "bz", 0) == ["T1997"]
    assert _defns(e, "hand", 0) == ["T001", "T1998"]
    assert len(e.zlist("shield", 0)) == 1
    assert _face_ups(e, "shield", 0) == ["T001"]


def test_pilot910_declare_not_offered_face_down_shield(rules):
    """裏向きシールドの宣言は提示されない（face_up ゲート）。攻撃は通常どおり進む。"""
    e = setup(rules, {"bz": ["T1998"], "shield": ["T1997"]},
              {"shield": ["T001"]}, seed=910)
    e.s.cards[_cid(e, "bz", 0, "T1998")].entered_turn = -1
    assert not e.s.cards[_cid(e, "shield", 0, "T1997")].face_up
    rec = []
    st = {"attack_key": "attack:T1998:player"}
    _drive(e, st, stop=lambda e_: len(e_.zlist("shield", 1)) == 0,
           record=rec)
    assert not any(key.startswith("declare:T1997:")
                   for d in rec for key in [o["key"] for o in d["options"]])
    assert _defns(e, "shield", 0) == ["T1997"]
    assert _defns(e, "bz", 0) == ["T1998"]
    assert e.s.cards[_cid(e, "bz", 0, "T1998")].tapped


def test_pilot910_declare_not_offered_cost_lt5(rules):
    """コスト4のアーマードの攻撃では宣言は提示されない（cost_ge: 5）。"""
    e = setup(rules, {"bz": ["T1999"], "hand": ["T1997"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=910)
    e.s.cards[_cid(e, "bz", 0, "T1999")].entered_turn = -1
    rec = []
    st = {"attack_key": "attack:T1999:player"}
    _drive(e, st, stop=lambda e_: len(e_.zlist("shield", 1)) == 0,
           record=rec)
    assert not any(key.startswith("declare:T1997:")
                   for d in rec for key in [o["key"] for o in d["options"]])
    assert _defns(e, "hand", 0) == ["T1997"]
    assert _defns(e, "bz", 0) == ["T1999"]


def test_pilot910_attack_trigger_looks(rules):
    """攻撃時の誘発で見る処理が走る（シールド＋1表向き、手札＋1）。"""
    e = setup(rules, {"bz": ["T1997"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=910)
    e.s.cards[_cid(e, "bz", 0, "T1997")].entered_turn = -1
    n_sh0 = len(e.zlist("shield", 0))
    n_hand0 = len(e.zlist("hand", 0))
    st = {"attack_key": "attack:T1997:player"}
    _drive(e, st, stop=lambda e_: len(e_.zlist("shield", 0)) == n_sh0 + 1)
    assert len(e.zlist("shield", 0)) == n_sh0 + 1
    assert _face_ups(e, "shield", 0) == ["T001"]
    assert len(e.zlist("hand", 0)) == n_hand0 + 1


# ---------- 実挙動: 実行置換＋表向きシールド裏返し ----------

def _spell_setup(rules, face_up=True):
    e = setup(rules, {"bz": ["T1997"], "shield": ["T001"]},
              {"hand": ["T003"], "mana": ["T003", "T003"]}, seed=910)
    cid = _cid(e, "shield", 0, "T001")
    if face_up:
        e.s.mut_card(cid).face_up = True
    return e, cid


def test_pilot910_spell_replaced(rules):
    """相手の呪文は置換され墓地へ行き、解決しない（ドロー無し）。表向きシールド1枚が裏向きになる。"""
    e, sh = _spell_setup(rules, face_up=True)
    rec = []
    st = {"play_key": "play:T003", "play_player": 1, "replace_key": "replace"}
    _drive(e, st, stop=lambda e_: _defns(e_, "graveyard", 1) == ["T003"],
           record=rec)
    assert st.get("replace_key_seen", "").startswith("replace:T1997:")
    assert sum(1 for d in rec if d["kind"] == "choose_replacement") == 1
    assert _defns(e, "hand", 1) == ["T001"]  # ターン開始ドロー1枚のみ
    assert _defns(e, "graveyard", 1) == ["T003"]
    assert not e.s.cards[sh].face_up
    assert _defns(e, "shield", 0) == ["T001"]


def test_pilot910_spell_declined(rules):
    """置換を断れば呪文は通常どおり解決する（ドロー2枚、墓地へ）。シールドは表向きのまま。"""
    e, sh = _spell_setup(rules, face_up=True)
    rec = []
    st = {"play_key": "play:T003", "play_player": 1, "replace_key": "decline"}
    _drive(e, st, stop=lambda e_: _defns(e_, "graveyard", 1) == ["T003"],
           record=rec)
    assert sum(1 for d in rec if d["kind"] == "choose_replacement") == 1
    assert _defns(e, "hand", 1) == ["T001", "T001", "T001"]
    assert _defns(e, "graveyard", 1) == ["T003"]
    assert e.s.cards[sh].face_up


def test_pilot910_creature_not_replaced(rules):
    """クリーチャーの召喚は置換されない（置換の諮問自体が出ない）。"""
    e = setup(rules, {"bz": ["T1997"], "shield": ["T001"]},
              {"hand": ["T001"], "mana": ["T001", "T001"]}, seed=910)
    e.s.mut_card(_cid(e, "shield", 0, "T001")).face_up = True
    rec = []
    st = {"play_key": "play:T001", "play_player": 1}
    _drive(e, st, stop=lambda e_: _defns(e_, "bz", 1) == ["T001"],
           record=rec)
    assert not any(d["kind"] == "choose_replacement" for d in rec)
    assert _defns(e, "bz", 1) == ["T001"]


def test_pilot910_no_face_up_shield_no_replace(rules):
    """表向きシールドが無ければ置換は諮問されない（if: exists ガード）。呪文は通常解決する。"""
    e, sh = _spell_setup(rules, face_up=False)
    assert not e.s.cards[sh].face_up
    rec = []
    st = {"play_key": "play:T003", "play_player": 1}
    _drive(e, st, stop=lambda e_: _defns(e_, "graveyard", 1) == ["T003"],
           record=rec)
    assert not any(d["kind"] == "choose_replacement" for d in rec)
    assert _defns(e, "hand", 1) == ["T001", "T001", "T001"]
    assert _defns(e, "graveyard", 1) == ["T003"]
    assert not e.s.cards[sh].face_up
