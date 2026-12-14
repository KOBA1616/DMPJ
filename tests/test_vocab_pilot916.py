# -*- coding: utf-8 -*-
"""第916弾: ignore_effects_from {not_multicolor} の追加＋実行時 enforcement
（dm26ex4-017「切札電融 モモムゲン」）— 新規語彙の拡張＋最小エンジン修正。

選定（rejects 605件を再センサス。統合ブランチ、HEAD 4cddb1b0 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、
  dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4、
  reversal_strike_hyperdimensional 3、dragheart_equip 2、
  hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
  aura_filter 1、outside_game_pack 1、outside_game_music 1。
  pure-1行589件、多重15件、gap空1件（dmex17-032、ドラグハート装備で範囲外）。
- 却下継続（再測定済み）: master_j_tornado (2、GR召喚3回を含むため範囲外）、
  king_cell (2、新カードタイプ＋合体召喚で別機構。raw も欠落あり）、
  venue_reference (2、partial null・text 空でデータ欠落）、ore_evolution (1、
  オレ進化は物理ギミック＋年齢条項で表せない）、look_replacement (1、見る・
  表向きにするイベント自体がエンジンに無い）、multicolor_mana_buso (1)／
  super_s_back (1、ドラグハート条項を含むため範囲外）、soul_evolution (1、
  並行する第913弾エージェントが実施中）、enters_replacement (1、超次元条項を
  含むため範囲外）、wd_field (1、WDフィールドの反転機構＋裏面の文面が rejects
  行・real.yaml・real_akashic.yaml のどこにも無い）、extra_turn_restriction
  (1、ウルトラ・セイバー対象が ??? でデータ欠落）、puzzle (1、□□□□ で文面
  欠落）、forbidden (1、禁断の封印・裏返し機構で別途の大機構）、double_power
  (1、第2条項が他カードのテキスト改変）、real_world_weather_condition (1、
  現実の気象情報依存で表せない）、master_gods (1、GR召喚3回を含むため範囲外）、
  copy_abilities (1、dmr03-008。常在型の取得は別形＋「q」能力の文面欠落）、
  dmc60-011 activate_when_can_attack（アンタップ攻撃＋攻撃可時の破壊は攻撃フ
  ロー手術で重い）、dm36-013 holy_field_grant_unspecified（「能力を持つ」が
  不特定）、dmex08-208 battle_power_external_count（チャンネル登録者数という
  外部実データ＋QRコードで表せない）、dm25ex3-rp4006
  distinct_soul_count_condition（異なるソウル数＋名前照合の別機構。ソウル基盤は
  913の未コミット）、dmex08-140 janken_text_filter（ジャンケン＋テキスト検索
  ＋D2フィールド）、dm23ex2-034 opponent_chooses_unused_mode（選択肢に GR・
  サイキックを含むため範囲外）、dm25ex3-rp4dm1 ddd_conditional_grant（D・D・
  D 条件付与の別機構）、dm36-005 jigoku_henrei（地獄返霊＝能力再使用の別機構）、
  dmex18-051 wondouble（両方のコストを払って両方の呪文を使う二重唱え基盤）、
  dm23rp1-t4 win_replacement_grandchild（「自分の孫がゲームに負ける時」という
  現実の人物条件で表せない）、dm24ex3-rp1s08 discard_replacement_summon（捨て
  置換＋全員召喚の別機構。候補としては残るがモモムゲンより重い）、dm25ex4-003
  ninja_k（跳次元召喚＝超次元を含むため範囲外）、dmex08-267（janken_loss_
  replace＋battle_outcome_replace。text 空・partial null でデータ欠落）、
  dmx15-002（g_link_360＋name_addition。G・リンク360の専用手順＋名前追加の別
  機構）、dm23ex3-005（first_time_be_chosen_protection＋mana_treat_as_all_
  civs。初回限定選択保護＋無色マナ全文明扱い＋裏向きマナの複合で重い）、
  dmrp16-008（infinite_cost＋opponent_order_deck_bottom＋spell_resolve_to_
  deck_bottom。3ギャップ複合）、dmrp12-024（オーラ条項を含むため範囲外）、
  dm26ex4-015（超次元条項を含むため範囲外）。
- 選定: dm26ex4-017／dm26ex4-sec019「切札電融 モモムゲン」（多重2:
  infinite_cost_power＋ignore_spell_effects）。main ce30c095 の converted
  に両 ID とも無く、main rejects に両行あり、重なりなし。dm26ex4-sec019 は
  同カードのシークレット版で、ラウンドでの alias 候補（過去の sec 版は alias
  付与と別登録の両方の前例あり。ラウンドで照合して決める）。

設計（新規語彙の拡張＋最小エンジン修正）:
- infinite_cost_power はドリフト: cost 999（dm22ex1-cho22 の ∞ コスト先例。
  raw cost "∞" → 登録値 999）、power 1073741824（2^30。dm26ex3-054 帝王坂
  ∞ の ∞ パワー先例）、mugen_climb {tap: 5, cost: 5, civs: [water,
  darkness, fire, nature]}（第914弾の形。_mana_choices が 4 文明各1＋残り
  1枚で合計5を満たす。climb は cost_override／cost_civs で印刷コスト 999 を
  迂回する。_climb_ready は mc の cost／civs を見る）。
- 他条項もすべてドリフト: EXライフ／ワールド・ブレイカー（キーワード登録済み）、
  first_time 攻撃→アンタップ（dmr09-008 形: trigger {first_time: true,
  when: {event: attack, subject: self}, effect: [untap self]}、同形39件）、
  static_if exists タップ→grant blocker（dm26sd1-o008 の static_if＋grant
  [blocker] 形＋dm23rp2x-022 の exists {filter: {tapped: true}} 形。自己を
  含む素の exists が原文どおり）。
- 新規語彙の拡張: `ignore_effects_from` に `{not_multicolor: true}` フィルタ
  形を追加し、第887弾で chars 集約のみで未配線だった ignore_effects_from の
  実行時 enforcement を配線する。これにより登録済み dmart26-002／
  dm26rp3-td001（{cost_le: 5}）の条項も初めて実際に働くようになる（第887弾
  の債務修復）。
- 仕様の照合は印刷コスト／文明で統一（定義から読む。再帰なし。コスト・文明
  の変更が絡む角は注記）。自分の効果は無視しない（target == source は除外）。
- ignore_effects_from の形検証は defs に無く、schema.py にも明示形が無い
  （mods.setdefault(k, {}) で何でも通る）ため、新形は現状でも通るが、defs
  検証と schema 明示形を追加する。
- 既存の ignore_effects_from 消費箇所は chars 集約（core.py:1092-1093）のみ
  で、テストも chars 表明だけ（test_vocab_pilot887.py:107）と実測確認済み。

並行作業の扱い（重要）:
- 同一ツリーで並行する第913弾エージェント（soul_evolution、ファイナル・
  ドッペル型）が proto T2012〜T2015・dataaudit.py・events.py・selectors.py・
  turn.py 等を未コミットで作業中。本弾はそのファイルに触らず、コミットには
  自分のファイルだけをステージすること（proto.yaml 等は -U3 差分＋context
  固定で git apply --cached。第914弾の教訓: -U0 差分は誤配置する）。
  並行作業の編集中に pytest が走ると読み込み時点の版で落ちることがあるため、
  失敗時は再実行で確認すること。

結論（新規語彙の拡張＋最小エンジン修正）:
- proto T2028（dm26ex4-017 形）/T2029（単色破壊呪文 cost 3）/T2030（多色
  破壊呪文 cost 4）/T2031（単色全体破壊呪文 cost 2）/T2032（単色出た時破壊）
  /T2033（単色パワー低下 -5000）/T2034（単色進化）/T2035（cost_le: 5 無視
  型）/T2036（単色破壊呪文 cost 6）。次の番号: パイロット917／プロト T2037。
- テスト駆動の罠: (1) pay_mana は選択肢1通りなら決定を出さないため支払い
  はタップ枚数で確かめること。(2) 候補1枚の choose、候補1枚の play_free は
  決定として現れないため、最終状態で assert すること。(3) ワールド・
  ブレイカーは1回の攻撃で相手のシールドをすべて割るため、2回攻撃試験では
  2回目をタップ状態のクリーチャーへの攻撃にすること（試験用凍結呪文 T024
  であらかじめタップしておく）。first_time は「各ターンの初回」なので、別
  ターンの初回攻撃では再びアンタップする。(4) クリーチャーへの攻撃は既定
  でタップ状態のものだけ（505.2）。(5) ターン1にドローはない。(6) setup
  直後（phase None）は _mana_choices が空で _play_options が空になるため、
  選択肢の確認は main 決定まで進めてから行うこと。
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

TEXT_MOMO = ("ムゲンクライム ５（自分のクリーチャーを５体タップし、 [wdfn05]支払って、このカードを自分の手札または墓地から実行してもよい）\n"
             "EXライフ\n"
             "ワールド・ブレイカー\n"
             "各ターン、はじめてこのクリーチャーが攻撃する時、アンタップする。\n"
             "自分のタップしているクリーチャーがあれば、このクリーチャーに「ブロッカー」を与える。\n"
             "多色ではない、クリーチャーの能力と呪文の効果を無視する。")


def _momomugen_abilities():
    return [
        {"kind": "trigger", "first_time": True,
         "when": {"event": "attack", "subject": "self"},
         "effect": [{"op": "untap",
                     "select": {"ref": "self", "count": 1}}]},
        {"kind": "static", "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "you",
                           "filter": {"types": ["creature"],
                                      "tapped": True}}},
         "mod": {"grant": ["blocker"]}},
        {"kind": "static", "affects": "self",
         "mod": {"ignore_effects_from": {"not_multicolor": True}}},
    ]


def _destroy_one():
    return {"op": "destroy",
            "select": {"zone": "bz", "owner": "any",
                       "filter": {"types": ["creature"]}, "count": 1}}


def _spell(did, name, civs, cost):
    return {"id": did, "name": name, "types": ["spell"], "civs": civs,
            "cost": cost, "mana": 1, "text": "", "spell": [_destroy_one()]}


def _creature(did, name, civs, cost, power, races, abilities=None):
    form = {"id": did, "name": name, "types": ["creature"], "civs": civs,
            "cost": cost, "power": power, "races": races, "mana": 1,
            "text": ""}
    if abilities is not None:
        form["abilities"] = abilities
    return form


FORM_2028 = {
    "id": "T2028", "name": "試験・モモムゲン型",
    "types": ["creature"], "civs": ["water", "darkness", "fire", "nature"],
    "cost": 999, "power": 1073741824,
    "races": ["ディスペクター", "∞マスター・ドラゴン", "ヒーロー・ドラゴン", "ジョーカーズ"],
    "mana": 1,
    "mugen_climb": {"tap": 5, "cost": 5,
                    "civs": ["water", "darkness", "fire", "nature"]},
    "keywords": ["ex_life", "world_breaker"],
    "text": TEXT_MOMO, "abilities": _momomugen_abilities(),
}

FORMS = {
    "T2028": FORM_2028,
    "T2029": _spell("T2029", "試験・単色破壊呪文", ["fire"], 3),
    "T2030": _spell("T2030", "試験・多色破壊呪文", ["water", "darkness"], 4),
    "T2031": {"id": "T2031", "name": "試験・単色全体破壊呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 2, "mana": 1,
              "text": "",
              "spell": [{"op": "destroy",
                         "select": {"zone": "bz", "owner": "any",
                                    "filter": {"types": ["creature"]},
                                    "count": "all"}}]},
    "T2032": _creature("T2032", "試験・単色出た時破壊", ["fire"], 4, 3000,
                       ["アウトレイジ"],
                       [{"kind": "trigger",
                         "when": {"event": "move", "to": "bz",
                                  "subject": "self"},
                         "effect": [_destroy_one()]}]),
    "T2033": _creature("T2033", "試験・単色パワー低下", ["fire"], 5, 4000,
                       ["アウトレイジ"],
                       [{"kind": "static",
                         "affects": {"zone": "bz", "owner": "opp",
                                     "filter": {"types": ["creature"]}},
                         "mod": {"power": {"amount": -5000}}}]),
    "T2034": {"id": "T2034", "name": "試験・単色進化",
              "types": ["creature", "evolution"], "civs": ["fire"],
              "cost": 6, "power": 6000, "races": ["アウトレイジ"],
              "mana": 1, "text": "",
              "evolve_from": {"types": ["creature"]}},
    "T2035": _creature("T2035", "試験・コスト５以下無視", ["fire"], 4, 4000,
                       ["アウトレイジ"],
                       [{"kind": "static", "affects": "self",
                         "mod": {"ignore_effects_from": {"cost_le": 5}}}]),
    "T2036": _spell("T2036", "試験・単色破壊呪文６", ["fire"], 6),
}


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _bz_cid(e, p, defn):
    for c in e.zlist("bz", p):
        if e.s.cards[c].controller == p and e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} not in bz of {p}")


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _tapped_bz(e, p):
    return sum(1 for c in e.zlist("bz", p)
               if e.s.cards[c].controller == p and e.s.cards[c].tapped)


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

def test_pilot916_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot916_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot916_form_matches_json_schema():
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


def test_pilot916_bad_ignore_effects_from_rejected():
    bad = copy.deepcopy(FORM_2028)
    bad["abilities"][2]["mod"]["ignore_effects_from"] = {}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_2028)
    bad2["abilities"][2]["mod"]["ignore_effects_from"] = {"cost_le": -1}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)
    bad3 = copy.deepcopy(FORM_2028)
    bad3["abilities"][2]["mod"]["ignore_effects_from"] = {"not_multicolor": False}
    with pytest.raises(DefError):
        parse_card(bad3, TABLES)
    bad4 = copy.deepcopy(FORM_2028)
    bad4["abilities"][2]["mod"]["ignore_effects_from"] = {"unknown_key": True}
    with pytest.raises(DefError):
        parse_card(bad4, TABLES)


# ---------- 実挙動: ムゲンクライム ----------

def test_pilot916_climb_from_hand(rules):
    """モモムゲンは手札からクライムで出られる。5体タップ＋水闇火自然各1＋残り
    1枚の5マナが支払われる。通常召喚（cost 999）の選択肢は出ない。
    （setup 直後は _mana_choices が空のため、main 決定まで進めてから見る。）"""
    e = setup(rules, {"bz": ["T2032", "T2033", "T2034", "T2035", "T2018"],
                      "hand": ["T2028"],
                      "mana": ["T2030", "T2017", "T2029", "T2027", "T001"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=916)
    st = {"play_keys": ["play:T2028:climb"], "play_times": 1}
    while True:
        d = e.advance()
        assert d is not None
        if d["kind"] == "main" and d["player"] == 0:
            break
        _answer(e, d, {})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2028" not in keys
    assert "play:T2028:climb" in keys
    _answer(e, d, st)
    _drive(e, st, stop=lambda e_: "T2028" in _defns(e_, "bz", 0))
    assert _defns(e, "bz", 0) == ["T2018", "T2028", "T2032", "T2033",
                                  "T2034", "T2035"]
    assert _tapped_mana(e, 0) == 5
    assert _tapped_bz(e, 0) == 5


# ---------- 実挙動: 効果の無視 ----------

def test_pilot916_single_color_destroy_ignored(rules):
    """相手の単色破壊呪文はモモムゲンを選べない。隣のクリーチャーが破壊され、
    モモムゲンは場に残る（決定経路）。"""
    e = setup(rules, {"bz": ["T2028", "T2032"], "shield": ["T001"]},
              {"hand": ["T2029"], "mana": ["T2019"] * 3,
               "shield": ["T001"]}, seed=916)
    st = {"play_player": 1, "play_keys": ["play:T2029"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2032" in _defns(e_, "graveyard", 0))
    assert _defns(e, "graveyard", 0) == ["T2032"]
    assert _defns(e, "bz", 0) == ["T2028"]


def test_pilot916_own_single_color_destroy_ignored(rules):
    """自分の単色破壊呪文もモモムゲンを選べない（自分の効果は無視しない、の
    反対側: 効果の発生源が自分でも、対象がモモムゲンなら無視される）。"""
    e = setup(rules, {"bz": ["T2028", "T2032"], "hand": ["T2029"],
                      "mana": ["T2029"] * 3, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=916)
    st = {"play_keys": ["play:T2029"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2032" in _defns(e_, "graveyard", 0))
    assert "T2032" in _defns(e, "graveyard", 0)   # 唱えた呪文自身も墓地へ行く
    assert _defns(e, "bz", 0) == ["T2028"]


def test_pilot916_multicolor_destroy_hits(rules):
    """多色の破壊呪文はモモムゲンを破壊できる（not_multicolor の対照）。"""
    e = setup(rules, {"bz": ["T2028"], "shield": ["T001"]},
              {"hand": ["T2030"], "mana": ["T2030"] * 4,
               "shield": ["T001"]}, seed=916)
    st = {"play_player": 1, "play_keys": ["play:T2030"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2028" in _defns(e_, "graveyard", 0))
    assert _defns(e, "graveyard", 0) == ["T2028"]
    assert _defns(e, "bz", 0) == []


def test_pilot916_destroy_all_survives(rules):
    """単色の全体破壊でもモモムゲンは生き残る（count: all 経路）。"""
    e = setup(rules, {"bz": ["T2028", "T2032"], "shield": ["T001"]},
              {"hand": ["T2031"], "mana": ["T2019"] * 2,
               "shield": ["T001"]}, seed=916)
    st = {"play_player": 1, "play_keys": ["play:T2031"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2032" in _defns(e_, "graveyard", 0))
    assert _defns(e, "graveyard", 0) == ["T2032"]
    assert _defns(e, "bz", 0) == ["T2028"]


def test_pilot916_enter_trigger_ignored(rules):
    """相手の単色クリーチャーの出た時破壊もモモムゲンを選べない。誘発の発生源
    自身だけが候補に残り、自壊する。"""
    e = setup(rules, {"bz": ["T2028"], "shield": ["T001"]},
              {"hand": ["T2032"], "mana": ["T2019"] * 4,
               "shield": ["T001"]}, seed=916)
    st = {"play_player": 1, "play_keys": ["play:T2032"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2032" in _defns(e_, "graveyard", 1))
    assert _defns(e, "graveyard", 1) == ["T2032"]
    assert _defns(e, "bz", 0) == ["T2028"]


def test_pilot916_static_power_reduction_ignored(rules):
    """相手の常在型パワー低下もモモムゲンには届かない。対照のバニラは下がる。"""
    e = setup(rules, {"bz": ["T2028"], "shield": ["T001"]},
              {"bz": ["T2033"], "shield": ["T001"]}, seed=916)
    assert e.chars_ro(_bz_cid(e, 0, "T2028"))["power"] == 1073741824
    e2 = setup(rules, {"bz": ["T2032"], "shield": ["T001"]},
               {"bz": ["T2033"], "shield": ["T001"]}, seed=916)
    assert e2.chars_ro(_bz_cid(e2, 0, "T2032"))["power"] < 3000


def test_pilot916_evolution_onto_ignored_works(rules):
    """モモムゲンへの進化は働く（進化元は効果の対象ではない）。T2034 が上に
    重なり、T2028 は下になる。"""
    e = setup(rules, {"bz": ["T2028"], "hand": ["T2034"],
                      "mana": ["T2029", "T2032", "T2033", "T2035", "T2036",
                               "T2019"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=916)
    st = {"play_keys": ["play:T2034"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2034" in _defns(e_, "bz", 0))
    assert _defns(e, "bz", 0) == ["T2028", "T2034"]
    tops = [e.s.cards[c].defn for c in e.bz_tops(0)]
    assert tops == ["T2034"]
    assert _tapped_mana(e, 0) == 6


def test_pilot916_cost_le_ignored(rules):
    """第887弾の cost_le 経路も enforcement で働く: cost 3 の破壊は T2035 を
    選べず、隣が破壊される。"""
    e = setup(rules, {"bz": ["T2035", "T2032"], "shield": ["T001"]},
              {"hand": ["T2029"], "mana": ["T2019"] * 3,
               "shield": ["T001"]}, seed=916)
    st = {"play_player": 1, "play_keys": ["play:T2029"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2032" in _defns(e_, "graveyard", 0))
    assert _defns(e, "graveyard", 0) == ["T2032"]
    assert _defns(e, "bz", 0) == ["T2035"]


def test_pilot916_cost_le_hits(rules):
    """cost 6 の破壊は T2035 に届く（cost_le: 5 の上限の対照）。"""
    e = setup(rules, {"bz": ["T2035"], "shield": ["T001"]},
              {"hand": ["T2036"], "mana": ["T2019"] * 6,
               "shield": ["T001"]}, seed=916)
    st = {"play_player": 1, "play_keys": ["play:T2036"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2035" in _defns(e_, "graveyard", 0))
    assert _defns(e, "graveyard", 0) == ["T2035"]
    assert _defns(e, "bz", 0) == []


# ---------- 実挙動: 初回攻撃アンタップ ----------

def test_pilot916_first_attack_untaps(rules):
    """各ターン初めての攻撃でモモムゲンはアンタップする。ワールド・ブレイカー
    で相手のシールド1枚が割れる。"""
    e = setup(rules, {"bz": ["T2028"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=916)
    st = {"attack_keys": ["attack:T2028:player"]}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert _defns(e, "shield", 1) == []
    assert not e.s.cards[_bz_cid(e, 0, "T2028")].tapped


def test_pilot916_second_attack_stays_tapped(rules):
    """2度目の攻撃ではアンタップしない（first_time はそのターンの初回限り）。
    ターン1: 試験用凍結呪文（T024）で相手クリーチャーをタップ→モモムゲン
    がプレイヤーへ攻撃（初回でアンタップ）→タップ状態のクリーチャーへ2度目
    の攻撃。ワールド・ブレイカーでシールドは1回で全て割れるため、2回目を
    プレイヤーへはできない。"""
    e = setup(rules, {"bz": ["T2028"], "hand": ["T024"],
                      "mana": ["T2030"], "shield": ["T001"]},
              {"bz": ["T2018"], "shield": ["T001"]}, seed=916)
    st = {"play_keys": ["play:T024"], "play_times": 1,
          "attack_keys": ["attack:T2028:player", "attack:T2028:T2018"]}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert _defns(e, "graveyard", 1) == ["T2018"]
    assert e.s.cards[_bz_cid(e, 0, "T2028")].tapped


# ---------- 実挙動: 条件付きブロッカー ----------

def test_pilot916_blocker_without_tapped(rules):
    """タップしているクリーチャーが無ければ、モモムゲンにブロッカーは無い。"""
    e = setup(rules, {"bz": ["T2028", "T2032"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=916)
    assert "blocker" not in e.chars_ro(_bz_cid(e, 0, "T2028"))["keywords"]


def test_pilot916_blocker_with_tapped(rules):
    """タップしているクリーチャーがあれば、モモムゲンにブロッカーが付く。
    （T2032 が攻撃してタップした後で見る。）"""
    e = setup(rules, {"bz": ["T2028", "T2032"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=916)
    st = {"attack_keys": ["attack:T2032:player"]}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert e.s.cards[_bz_cid(e, 0, "T2032")].tapped
    assert "blocker" in e.chars_ro(_bz_cid(e, 0, "T2028"))["keywords"]
