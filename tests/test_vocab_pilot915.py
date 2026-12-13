# -*- coding: utf-8 -*-
"""第915弾: 置いたカードの能力をすべて得る（dm24ex2-cho004「MAX-Gジョラゴン」）— 新 op `copy_abilities`。

選定（rejects 606件を再センサス。統合ブランチ、HEAD 87900a1e 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
  hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
  outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、
  dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、aura_filter 1、outside_game_pack 1、outside_game_music 1。
  pure-1行589件、多重15件、gap空1件（dmex17-032、ドラグハート装備で範囲外）。
- 却下継続（第910・912・914弾の記録＋再測定）: master_j_tornado (2、GR召喚3回を
  含むため範囲外）、king_cell (2、新カードタイプ＋合体召喚）、venue_reference
  (2、partial null・text 空でデータ欠落）、infinite_cost_power＋ignore_spell_effects
  （多重2、partial null。「多色ではない能力と呪文の効果を無視」は別機構）、
  ore_evolution (1、物理ギミック）、look_replacement (1、見るイベント自体がエンジンに
  無い）、multicolor_mana_buso (1、ドラグハート条項を含むため範囲外）、
  soul_evolution (1、並行する第913弾エージェントが実施中）、enters_replacement
  (1、超次元条項を含むため範囲外）、wd_field (1、WDフィールドの反転機構）、
  super_s_back (1、ドラグハート条項を含むため範囲外）、extra_turn_restriction
  (1、セイバー対象が ??? でデータ欠落。DM wiki でも対象は ??? のまま）、puzzle
  (1、□□□□ で文面欠落）、forbidden (1、禁断の封印・裏返し機構）、double_power
  (1、第2条項が他カードのテキスト改変）、battle_power_external_count (1、実在の
  登録者数）、activate_when_can_attack (1、dmc60-011)、
  holy_field_grant_unspecified（「能力を持つ」が不特定）、
  distinct_soul_count_condition (1、名前照合＋異なるソウル数の2機構）、
  first_time_be_chosen_protection＋mana_treat_as_all_civs（多重・dm23ex3-005。
  呪文詠唱時の無色マナ全文明扱いは支払い経路の別機構で重い）、g_link_360＋
  name_addition（多重・dmx15-002。G・リンク360の専用手順＋名前追加は別機構）、
  infinite_cost＋opponent_order_deck_bottom＋spell_resolve_to_deck_bottom
  （多重3・dmrp16-008）、seal_protection＋hyperdimensional_zone（多重・超次元つき）、
  battle_win_as_attacker＋psychic_filter（多重・dmr01-007。サイキックは範囲外）、
  sst_as_if_no_shield (1)、janken 系 3（janken_streak_count／janken_win_hand_event／
  janken_loss_replace＋battle_outcome_replace）、real_world_weather_condition
  (1、現実条件で表せない）、master_gods (1、マスターG・O・D・S 機構そのもの）、
  opt_reduce_then_destroy_chosen_own_creature＋cast_aura_from_graveyard
  （多重・dmrp12-024。オーラは範囲外）。
- 選定: dm24ex2-cho004「MAX-Gジョラゴン」（pure 1、copy_abilities）。第914弾の
  「期間つき付与と常在型の取得で非均一」を再測定: 期間つき付与の半分は新 op
  copy_abilities＋既存の ce mod.gain＋既存 duration until_next_opp_turn_end
  で解ける（ce の gain は abilities() の既存分岐で負の添字として返り、付与された
  誘発の種別は _active_grant_kinds が ce の gain から拾う）。常在型の取得
  （dmr03-008）は別形のまま残る（「q」能力の文面も欠落）。dmr03-008 の
  copy_abilities 行は解消しない。

設計（新 op＋最小エンジン修正）:
- 新 op copy_abilities {select, duration?}: 解決時にモデルの印刷能力をスナップ
  ショットし、duration の間、得る側に ce mod.gain で与える。特性（パワー・名前・
  種族・文明など）は写さない（第896弾の op become との違い。become は特性ごと
  置き換える）。choukon 印の能力は除く（超魂Xは下のカードのもので、得る側自身の
  能力ではない。第903弾の become 側と同じ扱い）。対象が無ければ何もしない。
  defs.py に count==1 の検証（become と同形）。schema 再生成は新 op の29行のみ。
  新規 state フィールドなし、Rust は従来どおり stale（_simple_effect のホワイト
  リストに copy_abilities が無いため非 plain → Python へフォールバック）。
- MAX-G の誘発（召喚時／自分のターンのはじめ）: draw 1 → 手札から1枚選ぶ
  （as: put_card）→ mana_put（マクロで move {to: mana, reason: put} に展開。
  discard もマクロで move {to: graveyard, reason: discard} に展開される。
  第914弾の観察）→ copy_abilities。置いた後の参照が要るため move に
  as: placed を付ける（op_move の bind が移動後の [cid, gen+1] を変数に入れる。
  400.8 で移動前の参照は死ぬ）。select は {ref: placed, filter: {any_of:
  [ジョーカーズ×creature／tamaseed、レクスターズ×creature／tamaseed]}}。
  合わなければ候補0で何もしない。duration は until_next_opp_turn_end
  （第276弾の既存 duration）。
- partial の S-MAX lose 置換と s_max: true はそのまま。

結論（新規語彙）:
- proto T2021（dm24ex2-cho004 形）/T2022（ジョーカーズ・攻撃時ドロー）/
  T2023（レクスターズ・攻撃時ドロー）/T2024（非ジョーカーズ・ドラゴン・攻撃時
  ドロー）/T2025（ジョーカーズ・タマシード・攻撃時ドロー）/T2026
  （ジョーカーズ・超魂X印＋攻撃時ドロー）/T2027（自然マナ型）。
  次の番号: パイロット916／プロト T2028。
- テスト駆動の罠: (1) 召喚酔いがあるため、召喚したターンに攻撃できない。
  付与された攻撃誘発の発火は、場に置いた状態からターン開始誘発で付与して
  攻撃する形で確かめる。(2) ターン開始誘発はターン1の開始にもターン2の開始
  にも発火しうる。付与の有無は状態（abilities の負の添字）で確かめ、発火は
  攻撃前後の山札枚数で確かめる。(3) choose_cards の option key は
  `{zone}:{defn}:{tapped}`（例 hand:T2022:0）のため、選ぶカードは key の
  defn 部分で指定する。(4) ターン1にドローはない。(5) pay_mana は選択肢
  1通りなら決定を出さない（core.py:1341）ため支払いはタップ枚数で確かめる
  こと。(6) 付与は次の相手ターンの終わりまで。ターン3の開始誘発は再付与を
  試みるが、選ぶカードがジョーカーズ／レクスターズでなければ付与されない。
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

TEXT_MAXG = ("S-MAX進化：自分がゲームに負ける時、かわりにこのクリーチャーを破壊するか、自分の手札から《MAX-Gジョラゴン》を１枚捨てる。\n"
             "W・ブレイカー\n"
             "このクリーチャーが召喚によって出た時、または自分のターンのはじめに、カードを１枚引き、その後、自分の手札を１枚マナゾーンに置く。こうしてマナゾーンに置いたカードが、ジョーカーズまたはレクスターズの、クリーチャーまたはタマシードなら、次の相手のターンの終わりまで、その置いたカードが持つ能力をすべて、このクリーチャーに与える。")


def _copy_grant():
    return {"op": "copy_abilities",
            "select": {"ref": "placed",
                       "filter": {"any_of": [
                           {"races": ["ジョーカーズ"], "types": ["creature"]},
                           {"races": ["ジョーカーズ"], "types": ["tamaseed"]},
                           {"races": ["レクスターズ"], "types": ["creature"]},
                           {"races": ["レクスターズ"], "types": ["tamaseed"]}]}},
            "duration": "until_next_opp_turn_end"}


def _draw_put_grant(when):
    return {"kind": "trigger", "when": when,
            "effect": [{"op": "draw", "count": 1},
                       {"op": "choose",
                        "select": {"zone": "hand", "owner": "you",
                                   "chooser": "you", "count": 1},
                        "as": "put_card"},
                       {"op": "mana_put",
                        "select": {"ref": "put_card", "count": 1},
                        "as": "placed"},
                       _copy_grant()]}


def _lose_replace():
    return {"kind": "replace", "optional": True, "when": {"event": "lose"},
            "instead": [{"op": "if",
                         "cond": {"exists": {"zone": "hand", "owner": "you",
                                            "filter": {"name": "MAX-Gジョラゴン"}}},
                         "then": [{"op": "modal",
                                   "modes": [[{"op": "move",
                                              "select": {"ref": "self", "count": 1},
                                              "to": "graveyard",
                                              "reason": "destroy"}],
                                             [{"op": "discard",
                                               "select": {"zone": "hand", "owner": "you",
                                                          "chooser": "you",
                                                          "filter": {"name": "MAX-Gジョラゴン"},
                                                          "count": 1}}]]}],
                         "else": [{"op": "move",
                                   "select": {"ref": "self", "count": 1},
                                   "to": "graveyard", "reason": "destroy"}]}]}


def _attack_draw():
    return {"kind": "trigger", "when": {"event": "attack", "subject": "self"},
            "effect": [{"op": "draw", "count": 1}]}


def _choukon_attack_draw():
    return {"kind": "trigger", "choukon": True,
            "when": {"event": "attack", "subject": "self"},
            "effect": [{"op": "draw", "count": 1}]}


def _maxg_abilities():
    return [_lose_replace(),
            _draw_put_grant({"event": "summon", "subject": "self"}),
            _draw_put_grant({"event": "turn_start", "player": "you"})]


FORM_2021 = {
    "id": "T2021", "name": "試験・MAX-G型",
    "types": ["creature", "evolution"], "civs": ["nature"],
    "cost": 6, "power": 11000,
    "races": ["マスター・ドラゴン", "ジョーカーズ", "レクスターズ"],
    "mana": 1, "s_max": True, "keywords": ["double_breaker"],
    "text": TEXT_MAXG, "abilities": _maxg_abilities(),
}


def _creature(did, name, civs, cost, power, races, abilities, types=None):
    return {"id": did, "name": name, "types": types or ["creature"],
            "civs": civs, "cost": cost, "power": power, "races": races,
            "mana": 1, "text": "", "abilities": abilities}


FORMS = {
    "T2021": FORM_2021,
    "T2022": _creature("T2022", "試験・ジョーカーズ型", ["nature"], 2, 2000,
                       ["ジョーカーズ"], [_attack_draw()]),
    "T2023": _creature("T2023", "試験・レクスターズ型", ["nature"], 2, 2000,
                       ["レクスターズ"], [_attack_draw()]),
    "T2024": _creature("T2024", "試験・ドラゴン型", ["nature"], 2, 2000,
                       ["ドラゴン"], [_attack_draw()]),
    "T2025": _creature("T2025", "試験・ジョーカーズ・タマシード型", ["nature"],
                       2, 2000, ["ジョーカーズ"], [_attack_draw()],
                       types=["tamaseed"]),
    "T2026": _creature("T2026", "試験・ジョーカーズ超魂型", ["nature"], 2, 2000,
                       ["ジョーカーズ"],
                       [_choukon_attack_draw(), _attack_draw()]),
    "T2027": _creature("T2027", "試験・自然マナ型", ["nature"], 1, 1000,
                       ["ビーストフォーク"], []),
}


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _maxg_cid(e, p=0):
    found = [c for c in e.zlist("bz", p)
             if e.s.cards[c].defn == "T2021"
             and e.s.cards[c].controller == p]
    return found[0] if found else None


def _granted(e, p=0):
    """ce mod.gain で得た能力（負の添字。become の -1000-／超魂の -5000- は無い）。"""
    cid = _maxg_cid(e, p)
    if cid is None:
        return []
    return [ab for i, ab in e.abilities(cid) if i < 0]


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
        want = st.get("choose_want")
        if want:
            hit = [i for i, key in enumerate(keys)
                   if f":{want}:" in key]
            if hit:
                e.answer([hit[0]])
                return
        e.answer(list(range(d.get("min", 1))))
    elif k == "choose_replacement":
        want = st.get("replace_want")
        if want:
            hit = [key for key in keys if key.startswith(want)]
            if hit:
                e.answer([keys.index(hit[0])])
                return
        if "decline" in keys:
            e.answer([keys.index("decline")])
        else:
            e.answer([0])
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

def test_pilot915_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot915_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot915_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_2021)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot915_bad_copy_abilities_rejected():
    bad = copy.deepcopy(FORM_2021)
    bad["abilities"][1]["effect"][3]["select"]["count"] = 2
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_2021)
    bad2["abilities"][1]["effect"][3]["duration"] = "until_next_year"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


# ---------- 実挙動: 召喚時誘発での付与 ----------

def _summon_setup(model, rules):
    return setup(rules, {"hand": ["T2021", model],
                         "mana": ["T2027"] * 6, "shield": ["T001"]},
                 {"shield": ["T001"]}, seed=915)


def test_pilot915_grant_on_summon_jokers(rules):
    """召喚時誘発でジョーカーズをマナに置けば、その攻撃時ドローを得る。
    パワー11000・名前は変わらない（become との違い）。"""
    e = _summon_setup("T2022", rules)
    st = {"play_keys": ["play:T2021"], "play_times": 1,
          "choose_want": "T2022"}
    _drive(e, st, stop=lambda e_: "T2022" in _defns(e_, "mana", 0))
    assert _defns(e, "mana", 0) == ["T2022", "T2027", "T2027", "T2027",
                                    "T2027", "T2027", "T2027"]
    assert _tapped_mana(e, 0) == 6
    got = _granted(e)
    assert len(got) == 1
    assert got[0]["kind"] == "trigger"
    assert got[0]["when"] == {"event": "attack", "subject": "self"}
    assert got[0]["effect"] == [{"op": "draw", "count": 1}]
    assert e.chars_ro(_maxg_cid(e))["power"] == 11000
    assert e.cdef(_maxg_cid(e)).name == "試験・MAX-G型"


def test_pilot915_grant_on_summon_rexstars(rules):
    """レクスターズも付与の対象。"""
    e = _summon_setup("T2023", rules)
    st = {"play_keys": ["play:T2021"], "play_times": 1,
          "choose_want": "T2023"}
    _drive(e, st, stop=lambda e_: "T2023" in _defns(e_, "mana", 0))
    got = _granted(e)
    assert len(got) == 1
    assert got[0]["effect"] == [{"op": "draw", "count": 1}]


def test_pilot915_no_grant_non_jokers(rules):
    """ジョーカーズでもレクスターズでもないドラゴンを置いても付与なし。"""
    e = _summon_setup("T2024", rules)
    st = {"play_keys": ["play:T2021"], "play_times": 1,
          "choose_want": "T2024"}
    _drive(e, st, stop=lambda e_: "T2024" in _defns(e_, "mana", 0))
    assert _granted(e) == []


def test_pilot915_grant_tamaseed(rules):
    """ジョーカーズのタマシードも付与の対象。"""
    e = _summon_setup("T2025", rules)
    st = {"play_keys": ["play:T2021"], "play_times": 1,
          "choose_want": "T2025"}
    _drive(e, st, stop=lambda e_: "T2025" in _defns(e_, "mana", 0))
    got = _granted(e)
    assert len(got) == 1
    assert got[0]["effect"] == [{"op": "draw", "count": 1}]


def test_pilot915_choukon_stripped(rules):
    """超魂X印の能力は写さない。平の攻撃時ドローだけが付与される。"""
    e = _summon_setup("T2026", rules)
    st = {"play_keys": ["play:T2021"], "play_times": 1,
          "choose_want": "T2026"}
    _drive(e, st, stop=lambda e_: "T2026" in _defns(e_, "mana", 0))
    got = _granted(e)
    assert len(got) == 1
    assert not got[0].get("choukon")
    assert got[0]["effect"] == [{"op": "draw", "count": 1}]


# ---------- 実挙動: ターン開始誘発での付与と発火 ----------

def test_pilot915_granted_trigger_fires(rules):
    """場に置いた状態からターン開始誘発で付与し、そのターンに攻撃すれば
    付与された攻撃時ドローが発火して山札が1枚減る。"""
    e = setup(rules, {"bz": ["T2021"], "hand": ["T2022"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=915)
    st = {"choose_want": "T2022"}
    _drive(e, st, stop=lambda e_: len(_granted(e_)) == 1)
    assert _defns(e, "mana", 0) == ["T2022"]
    before = len(e.zlist("deck", 0))
    st["attack_keys"] = ["attack:T2021:player"]
    _drive(e, st, stop=lambda e_: len(e.zlist("deck", 0)) == before - 1)
    assert len(e.zlist("deck", 0)) == before - 1


def test_pilot915_grant_expires(rules):
    """付与は次の相手ターンの終わりまで。ターン3には残っていない。
    ターン3の開始誘発は T001 を置くが、対象外のため再付与されない。"""
    e = _summon_setup("T2022", rules)
    st = {"play_keys": ["play:T2021"], "play_times": 1,
          "choose_want": "T2022"}
    _drive(e, st, stop=lambda e_: len(_granted(e_)) == 1)
    assert len(_granted(e)) == 1
    _drive(e, st, stop=lambda e_: e.s.turn == 3)
    assert e.s.turn == 3
    assert _granted(e) == []
    assert "T2022" in _defns(e, "mana", 0)
