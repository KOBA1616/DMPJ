# -*- coding: utf-8 -*-
"""第917弾: skip_turn＋move order_by＋resolve_position＋セレクタ ref のリスト形
（dmrp16-008「夢幻の無」）— 新規語彙＋最小エンジン修正。

選定（rejects 603件を再センサス。統合ブランチ、HEAD b0914ae8 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、
  dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4、
  reversal_strike_hyperdimensional 3、dragheart_equip 2、
  hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
  aura_filter 1、outside_game_pack 1、outside_game_music 1。
  pure-1行589件、多重13件、gap空1件（dmex17-032、ドラグハート装備で範囲外）。
- 却下継続（再測定済み）: wd_field（第301・316・318・320弾で評価済み却下。
  場ゾーン新設級で各カード固有の機構。DMRP16 圏外の話として再提案しない）、
  king_cell (2、評価済み却下）、look_replacement (1、look/reveal のイベント化
  は深いエンジン手術のため見送り）、master_j_tornado (2)／master_gods (1、
  GR召喚条項を含むため範囲外）、multicolor_mana_buso (1)／super_s_back (1、
  ドラグハート条項を含むため範囲外）、enters_replacement (1、超次元条項を含む
  ため範囲外）、soul_evolution (1、並行する第913弾エージェントが実施中）、
  copy_abilities (1、dmr03-008。「q」能力の文面が欠落しており正確に表せない）、
  extra_turn_restriction (1、公式文に ??? がありデータ不完全）、double_power
  (1、テキスト書き換え条項が表せない）、ore_evolution (1、物理ギミック＋年齢
  依存で表せない）、puzzle (1、実世界のパズル要素）、
  real_world_weather_condition (1、実世界の気象情報に依存）、forbidden (1、
  封印＋裏返しの大機構で1弾では重すぎる）、venue_reference (2、text・partial
  なしでデータ無し）、dm23ex3-005（多重2: first_time_be_chosen_protection＋
  mana_treat_as_all_civs。どちらも新しい条件付き機構で深い）、dmex08-267
  （多重2: janken_loss_replace＋battle_outcome_replace。text・partial なし。
  じゃんけんは実世界ミニゲーム）、dmx15-002（多重2: g_link_360＋
  name_addition。ゴッド・リンクの大機構）、dm26ex4-015（多重2。超次元条項で
  範囲外）、dmrp12-024（多重2。オーラ条項で範囲外）。
- 選定: dmrp16-008「夢幻の無」（多重3: infinite_cost＋
  opponent_order_deck_bottom＋spell_resolve_to_deck_bottom）。main 8c966c32
  の converted に無く、main rejects に同3ギャップで1行あり、重なりなし。

設計（新規語彙＋最小エンジン修正）:
- infinite_cost はドリフト: cost 999（dm22ex1-cho22／dm26ex4-017 の ∞
  コスト先例）。
- ムゲンクライム ４はドリフト: mugen_climb {tap: 4, cost: 4, civs: [water,
  darkness]}（第914弾の形。手札／墓地ループと _climb_ready、h_play の climb
  分岐は呪文にも汎用。climb 選択時は cost_override＝4、cost_civs＝[water,
  darkness] が付き、印刷コスト 999 の支払いは迂回される）。
- 新 op skip_turn {player}: extra_turns と同形の待ち行列 skip_turns に積み、
  h_turn が次のターン開始時に消費する。追加ターンと違い、とばすのは「次に
  そのプレイヤーが行うはずのターン」1つ。skip 消費ループは extra_turn の
  消費も行う（とばされた追加ターンは失われる）。新しい Python state フィールド
  には同じパイロットで Rust state.rs のミラーを追加する（第917弾: skip_turns:
  Vec<i64>。cargo が無いため rust_stamp は stale のまま）。
- move op の新キー order_by（"you"/"opp"、既定 "you"）: order: choose の
  時の order_cards の諮問先を変える。「相手はそれらを好きな順序で山札の下に
  置く」用。
- 面項目 resolve_position（"top"/"bottom"、既定 "top"）: resolve_to と同形。
  Face と CardDef の両方にフィールド追加。_load_face は既定値＋raw 直読＋
  POSITIONS での検証。turn.py の解決後移動は t.get("resolve_position",
  d.resolve_position or "top") を見る。card.schema.json は再生成し、自分の
  ハンクだけを分割ステージングする（並行913弾の souls／enter_mana_tapped
  21行分が混ざるため。ignore_effects_from の並び替えハンクは第916弾の
  コミット済みファイルと fresh regen の差異による再生成アーティファクトで、
  自分のものではないため含めない）。
- セレクタ ref のリスト形（ref: [var1, var2]）: candidates() の ref 分岐で
  複数変数の参照を連結する。defs.py の selector() は ref の型検査をしていな
  いため変更不要。schema.py の selector の ref 型を string から
  string-or-array-of-strings に変える。副次経路のガード: bundle_canon.py の
  _resolve_src はリスト ref で束ね先ゾーンが1つに定まらなければ "?" を返す。
  zone_graph.py の _moves_of は Move.ref に文字列の時のみ ref を渡す。
  rustcore.py の _simple_selector／_simple_cands はリスト ref で False を
  返し全経路に落ちるため安全。
- 他条項はすべてドリフト: カードを1枚引く → draw {count: 1}。「相手は次の
  自身のターンをとばしてもよい。そうしなければ」→ may {player: opp, body:
  [skip_turn {player: opp}], else: [...]}（op_may は player＋else を既に持
  つ）。相手の手札を見ないで1枚選ぶ → choose＋chooser: random（第185弾の
  「見ないで選ぶ」イディオム。先例 dm12-025／dm12-046／dm18-070／
  dm18-112）。相手のクリーチャー1体を選ぶ → choose。2枚を山札の下へ →
  move {select: {ref: [hand_pick, crea_pick]}, to: deck, position: bottom,
  reason: put, order: choose, order_by: opp}。水または闇のクリーチャーを手札
  または墓地から出す → may {body: [play_free {select: {zone: [hand,
  graveyard], owner: you, filter: {types: [creature], civs: [water,
  darkness]}, count: 1}}]}（zone リストの先例 dm05-058／dmex18-014。civs
  フィルタは積集合判定）。唱えた後、墓地のかわりに山札の下に置く → 面項目
  resolve_to: deck＋resolve_position: bottom（recycle は墓地からの代替コス
  ト詠唱専用のため使えない。after_resolve は _load_face が raw から読まない
  ため dead data。spell_after は解決後の移動より前に走るため使えない）。
  races: [チーム零] は呪文にも付けられる（converted の呪文173件が races を
  持ち、dm23bd3-014 有象夢造も チーム零）。
- 境界条件: 相手の手札またはクリーチャーが無い時は選べる方だけを動かす
  （select は候補0件で空を返す）。skip した場合は else 分岐は走らない。

並行作業の扱い（重要）:
- 同一ツリーで並行する第913弾エージェント（soul_evolution、ファイナル・
  ドッペル型）が proto T2012〜T2015・dataaudit.py・defs.py・schema.py・
  events.py・selectors.py・turn.py・card.schema.json・docs/vocab-pilot.md 等
  を未コミットで作業中。本弾はそのファイルの自分のハンクだけを -U3 差分＋
  context 固定で分割ステージングすること（第914弾の教訓: -U0 差分は誤配置
  する）。T2012〜T2015 は使わないこと。

結論（新規語彙＋最小エンジン修正）:
- proto T2037（dmrp16-008 形）/T2038（スキップ試験呪文）/T2039（束ね移動
  試験呪文）/T2040（解決位置試験呪文）/T2041（追加後スキップ試験呪文）。
  次の番号: パイロット918／プロト T2042。
- テスト駆動の罠: (1) 候補1枚の choose、支払い組み合わせ1通りの
  pay_mana、候補1枚の play_free は決定として現れないため、最終状態で
  assert すること。(2) setup 直後（phase None）は _mana_choices が空で
  _play_options が空になるため、選択肢の確認は main 決定まで進めてから行う
  こと。(3) ターン1にドローはない。(4) order_cards の答えは選択肢の添字の
  列で、cids はその順に並べ替えられてから1枚ずつ置かれる（position bottom
  では最後に置いたものが山札の一番下＝deck[-1] になる）。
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

TEXT_917 = ("ムゲンクライム ４（自分のクリーチャーを４体タップし、 [wd04]支払って、この呪文を自分の手札または墓地から唱えてもよい）\n"
            "カードを１枚引く。\n"
            "相手は次の自身のターンをとばしてもよい。そうしなければ、自分は、相手の手札を見ないで１枚選び、相手のクリーチャーを１体選ぶ。相手はそれらを好きな順序で山札の下に置く。その後、水または闇のクリーチャーを１体、自分の手札または墓地からバトルゾーンに出してもよい。\n"
            "この呪文を唱えた後、墓地のかわりに山札の下に置く。")


def _mugen_no_spell():
    return [
        {"op": "draw", "count": 1},
        {"op": "may", "player": "opp",
         "body": [{"op": "skip_turn", "player": "opp"}],
         "else": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp", "count": 1, "chooser": "random"},
              "as": "hand_pick"},
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp", "filter": {"types": ["creature"]}, "count": 1},
              "as": "crea_pick"},
             {"op": "move",
              "select": {"ref": ["hand_pick", "crea_pick"]},
              "to": "deck", "position": "bottom", "reason": "put",
              "order": "choose", "order_by": "opp"},
             {"op": "may",
              "body": [{"op": "play_free",
                        "select": {"zone": ["hand", "graveyard"], "owner": "you",
                                   "filter": {"types": ["creature"], "civs": ["water", "darkness"]},
                                   "count": 1}}]},
         ]},
    ]


def _bundle_move_spell():
    return [
        {"op": "choose",
         "select": {"zone": "hand", "owner": "opp", "count": 1, "chooser": "random"},
         "as": "hand_pick"},
        {"op": "choose",
         "select": {"zone": "bz", "owner": "opp", "filter": {"types": ["creature"]}, "count": 1},
         "as": "crea_pick"},
        {"op": "move",
         "select": {"ref": ["hand_pick", "crea_pick"]},
         "to": "deck", "position": "bottom", "reason": "put",
         "order": "choose", "order_by": "opp"},
    ]


FORM_2037 = {
    "id": "T2037", "name": "夢幻の無",
    "types": ["spell"], "civs": ["water", "darkness"],
    "cost": 999, "mana": 1, "races": ["チーム零"],
    "mugen_climb": {"tap": 4, "cost": 4, "civs": ["water", "darkness"]},
    "resolve_to": "deck", "resolve_position": "bottom",
    "text": TEXT_917, "spell": _mugen_no_spell(),
}

FORM_2038 = {
    "id": "T2038", "name": "試験・スキップ呪文",
    "types": ["spell"], "civs": ["water"],
    "cost": 1, "mana": 1, "text": "",
    "spell": [{"op": "skip_turn", "player": "opp"}],
}

FORM_2039 = {
    "id": "T2039", "name": "試験・束ね移動呪文",
    "types": ["spell"], "civs": ["water"],
    "cost": 1, "mana": 1, "text": "",
    "spell": _bundle_move_spell(),
}

FORM_2040 = {
    "id": "T2040", "name": "試験・解決位置呪文",
    "types": ["spell"], "civs": ["water"],
    "cost": 1, "mana": 1, "text": "",
    "resolve_to": "deck", "resolve_position": "bottom",
    "spell": [{"op": "draw", "count": 1}],
}

FORM_2041 = {
    "id": "T2041", "name": "試験・追加後スキップ呪文",
    "types": ["spell"], "civs": ["water"],
    "cost": 1, "mana": 1, "text": "",
    "spell": [{"op": "extra_turn", "player": "opp"},
              {"op": "skip_turn", "player": "opp"}],
}

FORMS = {
    "T2037": FORM_2037,
    "T2038": FORM_2038,
    "T2039": FORM_2039,
    "T2040": FORM_2040,
    "T2041": FORM_2041,
}


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _deck_defns(e, p):
    return [e.s.cards[c].defn for c in e.zlist("deck", p)]


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _tapped_bz(e, p):
    return sum(1 for c in e.zlist("bz", p)
               if e.s.cards[c].controller == p and e.s.cards[c].tapped)


def _cid(e, zone, p, defn):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} not in {zone} of {p}")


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
        wants = st.get("yes_no") or ["yes"]
        i = st.get("yes_no_i", 0)
        st["yes_no_i"] = i + 1
        want = wants[i] if i < len(wants) else "yes"
        e.answer([keys.index(want)])
    elif k == "choose_cards":
        if st.get("choose_max"):
            e.answer(list(range(d.get("max", d.get("min", 1)))))
        else:
            e.answer(list(range(d.get("min", 1))))
    elif k == "order_cards":
        want = st.get("order_want")
        if want is not None:
            e.answer(list(want))
        else:
            e.answer(list(range(d.get("min", len(keys)))))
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

def test_pilot917_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot917_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot917_form_matches_json_schema():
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


def test_pilot917_bad_resolve_position_rejected():
    bad = copy.deepcopy(FORM_2037)
    bad["resolve_position"] = "middle"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_2038)
    bad2["spell"] = [{"op": "skip_turn", "player": "nobody"}]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


# ---------- 実挙動: skip_turn ----------

def test_pilot917_skip_turn_skips_next(rules):
    """相手の次のターンをとばす。唱えた直後は skip_turns に積まれ、ターンが
    進む時に消費されて、相手のターンは来ない（ターン2は再び自分のターン）。"""
    # 手札に T1120 を残す: 解決後も main 決定が出るため、ターンが終わる前に
    # stop で止まり、skip_turns の中身を観測できる（残り札が無ければ main は
    # 自動 pass され、1 回の advance() でターンが終わってしまう）。
    e = setup(rules, {"hand": ["T2038", "T1120"],
                      "mana": ["T532", "T874"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=917)
    st = {"play_keys": ["play:T2038"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2038" in _defns(e_, "graveyard", 0))
    assert list(e.s.skip_turns) == [1]
    _drive(e, st, stop=lambda e_: e.s.turn >= 2)
    assert e.s.active == 0
    assert list(e.s.skip_turns) == []


def test_pilot917_double_skip_skips_two_turns(rules):
    """skip を2回積めば、相手のターンは2回連続でとばされる（待ち行列は
    1件ずつ消費される）。"""
    e = setup(rules, {"hand": ["T2038", "T2038", "T1120"],
                      "mana": ["T532", "T874", "T2017"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=917)
    st = {"play_keys": ["play:T2038"], "play_times": 2}
    _drive(e, st,
           stop=lambda e_: _defns(e_, "graveyard", 0).count("T2038") == 2)
    # stop 時点では既にターン2に入っており、1件目の skip は遷移で消費済み。
    # 2件積まれたことの証明はターン3（もう1回とばされること）で行う。
    assert list(e.s.skip_turns) == [1]
    _drive(e, st, stop=lambda e_: e.s.turn >= 2)
    assert e.s.active == 0
    assert list(e.s.skip_turns) == [1]
    _drive(e, st, stop=lambda e_: e.s.turn >= 3)
    assert e.s.active == 0
    assert list(e.s.skip_turns) == []


def test_pilot917_extra_turn_skipped(rules):
    """追加ターンも skip で失われる。相手の追加ターンが積まれていても、
    skip があればその追加ターンは来ない（ターン2は再び自分のターン）。"""
    e = setup(rules, {"hand": ["T2041", "T1120"],
                      "mana": ["T532", "T874"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=917)
    st = {"play_keys": ["play:T2041"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2041" in _defns(e_, "graveyard", 0))
    assert list(e.s.extra_turns) == [1]
    assert list(e.s.skip_turns) == [1]
    _drive(e, st, stop=lambda e_: e.s.turn >= 2)
    assert e.s.active == 0
    assert list(e.s.extra_turns) == []
    assert list(e.s.skip_turns) == []


# ---------- 実挙動: resolve_position ----------

def test_pilot917_resolve_position_bottom(rules):
    """resolve_to: deck＋resolve_position: bottom の呪文は、解決後に山札の
    一番下（一番最後）に置かれる。墓地には行かない。"""
    e = setup(rules, {"hand": ["T2040", "T1120"],
                      "mana": ["T532", "T874"], "shield": ["T001"]},
              {"shield": ["T001"]}, seed=917)
    cid = _cid(e, "hand", 0, "T2040")
    st = {"play_keys": ["play:T2040"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2040" in _defns(e_, "deck", 0))
    assert "T2040" not in _defns(e, "graveyard", 0)
    assert e.zlist("deck", 0)[-1] == cid


# ---------- 実挙動: ref のリスト形＋order_by ----------

def test_pilot917_bundle_move_order_by_opp(rules):
    """2つの変数を束ねた移動は、相手の手札1枚と相手のクリーチャー1体の
    両方を山札の下へ動かす。並び順の決定は相手に諮られ（order_by: opp）、
    答えた順のとおりに置かれる（最後に置いたものが一番下）。"""
    e = setup(rules, {"hand": ["T2039", "T1120"],
                      "mana": ["T532", "T874"], "shield": ["T001"]},
              {"hand": ["T001"], "bz": ["T2027"], "shield": ["T001"]},
              seed=917)
    hand_cid = _cid(e, "hand", 1, "T001")
    crea_cid = _cid(e, "bz", 1, "T2027")
    st = {"play_keys": ["play:T2039"], "play_times": 1, "order_want": [1, 0]}
    rec = []
    _drive(e, st, record=rec,
           stop=lambda e_: hand_cid in e.zlist("deck", 1)
           and crea_cid in e.zlist("deck", 1))
    orders = [d for d in rec if d["kind"] == "order_cards"]
    assert orders and orders[0]["player"] == 1
    assert hand_cid not in e.zlist("hand", 1)
    assert _defns(e, "hand", 1) == []
    assert "T2027" not in _defns(e, "bz", 1)
    assert e.zlist("deck", 1)[-2] == crea_cid
    assert e.zlist("deck", 1)[-1] == hand_cid


# ---------- 実挙動: 夢幻の無（T2037）----------

def _mugen_setup(rules, t2037_zone):
    # 手札の T1659（火・コスト1）と5枚目のマナ T2029（火）は、解決後も main
    # 決定が出るための残り札／残りマナ。解決直後の状態（タップ数・skip 積み・
    # 山札の一番下）をターンが終わる前に stop で観測するための仕掛け。
    # T1659 は火のため play_free（水／闇クリーチャー）の候補にならない。
    # クライムの支払いコンボは [T532, T874, T2017, T872] の1通りで、T2029
    # が残ることは実測済み。
    p0 = {"bz": ["T1120", "T1062", "T1460", "T1615"],
          "hand": ["T1659"],
          "mana": ["T532", "T874", "T2017", "T872", "T2029"],
          "graveyard": ["T2018"], "shield": ["T001"]}
    p0.setdefault(t2037_zone, []).append("T2037")
    return setup(rules, p0,
                 {"hand": ["T001"], "bz": ["T2027"], "shield": ["T001"]},
                 seed=917)


def test_pilot917_mugen_climb_from_hand(rules):
    """夢幻の無は手札からクライムで唱えられる（通常召喚の選択肢は出ない）。
    4体タップ＋水闇4マナが支払われる。相手が skip を断れば else が走る:
    1枚引く、相手の手札とクリーチャーが山札の下へ（相手が決めた順で）、
    墓地の水／闇クリーチャーが出る。呪文自体は山札の一番下へ。"""
    e = _mugen_setup(rules, "hand")
    t2037 = _cid(e, "hand", 0, "T2037")
    hand_cid = _cid(e, "hand", 1, "T001")
    crea_cid = _cid(e, "bz", 1, "T2027")
    while True:
        d = e.advance()
        assert d is not None
        if d["kind"] == "main" and d["player"] == 0:
            break
        _answer(e, d, {})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2037" not in keys
    assert "play:T2037:climb" in keys
    st = {"play_keys": ["play:T2037:climb"], "play_times": 1,
          "yes_no": ["no", "yes"], "order_want": [1, 0]}
    _answer(e, d, st)
    rec = []
    _drive(e, st, record=rec,
           stop=lambda e_: "T2037" in _defns(e_, "deck", 0))
    orders = [d for d in rec if d["kind"] == "order_cards"]
    assert orders and orders[0]["player"] == 1
    assert _defns(e, "hand", 0) == ["T001", "T1659"]   # 1枚引いた（唱えた呪文の分）＋残した T1659
    assert list(e.s.skip_turns) == []
    assert hand_cid not in e.zlist("hand", 1)
    assert _defns(e, "hand", 1) == []
    assert "T2027" not in _defns(e, "bz", 1)
    assert e.zlist("deck", 1)[-2] == crea_cid
    assert e.zlist("deck", 1)[-1] == hand_cid
    assert "T2018" in _defns(e, "bz", 0)   # 墓地から出た
    assert "T2018" not in _defns(e, "graveyard", 0)
    assert e.zlist("deck", 0)[-1] == t2037
    assert _tapped_bz(e, 0) == 4
    assert _tapped_mana(e, 0) == 4


def test_pilot917_mugen_accept_skip(rules):
    """相手が skip を受ければ else は走らない: 手札もクリーチャーも残り、
    墓地のクリーチャーも出ない。呪文は山札の一番下へ。相手の次のターンは
    とばされる。"""
    e = _mugen_setup(rules, "hand")
    t2037 = _cid(e, "hand", 0, "T2037")
    st = {"play_keys": ["play:T2037:climb"], "play_times": 1,
          "yes_no": ["yes"]}
    _drive(e, st, stop=lambda e_: "T2037" in _defns(e_, "deck", 0))
    assert _defns(e, "hand", 1) == ["T001"]
    assert _defns(e, "bz", 1) == ["T2027"]
    assert "T2018" in _defns(e, "graveyard", 0)
    assert "T2018" not in _defns(e, "bz", 0)
    assert e.zlist("deck", 0)[-1] == t2037
    assert list(e.s.skip_turns) == [1]
    _drive(e, st, stop=lambda e_: e.s.turn >= 2)
    assert e.s.active == 0
    assert list(e.s.skip_turns) == []


def test_pilot917_mugen_climb_from_graveyard(rules):
    """夢幻の無は墓地からもクライムで唱えられる。解決後は山札の一番下へ。
    （相手が skip を受ける短い経路で確認する。）"""
    e = _mugen_setup(rules, "graveyard")
    t2037 = _cid(e, "graveyard", 0, "T2037")
    while True:
        d = e.advance()
        assert d is not None
        if d["kind"] == "main" and d["player"] == 0:
            break
        _answer(e, d, {})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2037:climb" in keys
    st = {"play_keys": ["play:T2037:climb"], "play_times": 1,
          "yes_no": ["yes"]}
    _answer(e, d, st)
    _drive(e, st, stop=lambda e_: "T2037" in _defns(e_, "deck", 0))
    assert "T2037" not in _defns(e, "graveyard", 0)
    assert e.zlist("deck", 0)[-1] == t2037
    assert list(e.s.skip_turns) == [1]
    assert _tapped_bz(e, 0) == 4
    assert _tapped_mana(e, 0) == 4
