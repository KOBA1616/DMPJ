"""語彙パイロット第451弾: 「自分の手札に加える
シールドカードは「S・トリガー」を得る」
（shield_grant、pure 3件全件）。

センサス（rejects 1,880件を取り直し）: pure 1,732件
（972家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下（ロングテール）。第450弾で
個別評価して見送った同格候補（cost_sum_of_revealed /
spell_replay / shield_manipulation / dokindam_gacha /
victory_icon_filter / climax_dorongo / doron_go /
cancel_attack / next_spell_cost_reduction / flying）と
評価済み却下・残置群は覆す根拠が無く再提案しない。
dynamic_name_reference_filter（pure 4）は動的な名前
参照そのものが別機構で、conditional_resummon
（pure 3）は3件とも機構が異なる（バウンス＋条件つき
再召喚／アンタップ時破壊の墓地復活／ターン終わりの
墓地再登場）ためファミリーとして均一でない。

選定根拠: shield_grant は pure 3件すべてが同型
（「手札に加えるシールドカードが S・トリガーを
得る」）で、3件とも partial は骨格完備・未解決は
本 gap 1件だけ。形はすべて登録済みの確立形の
ドリフト（追加語彙・エンジン・defs・スキーマ
変更なし）:
- 常在型は登録済み dm23ex3-tr06 / dmsp02-008
  （「俺」の頂 ライオネル）の static {affects:
  {zone: shield, owner: you}, mod: {grant:
  [s_trigger]}}（notes に「シールドへのキーワード
  付与は affects の zone に shield を指定した」と
  明記）にフィルタを付けた形。第449弾の deny
  [s_trigger]（dm28-025）と対になる付与側で、
  キーワード s_trigger 自体の展開（keywords.yaml:
  zone: shield・affects: self・allow: [s_trigger]）を
  grant 経由で得る。
- 誘発でそのターンだけ与える形は登録済み
  dmex12-028 の modify {select: {zone: shield,
  owner: you, count: all}, mod: {grant: [s_trigger]},
  dynamic: true}（期間中に新たに置かれたシールド
  にも及ぶ）そのもの。期間が「そのターン」なので
  duration: end_of_turn で足りる。

対象（3件とも補完は abilities のみ。text・keywords
は partial の時点で公式全文・完備）:
- dmx11-003 ガイアール・ディエス: static
  {affects: {zone: shield, owner: you, filter:
  {civs: [fire], races: [ハンター], cost_le: 5}},
  mod: {grant: [s_trigger]}}（alias promoy10-033）
- dmx18-024 純白の翼 キグナシオン: trigger
  {when: {event: move, to: graveyard, reason:
  destroy, subject: self}, if: {is_turn: opp},
  effect: [modify {select: {zone: shield, owner:
  you, count: all}, mod: {grant: [s_trigger]},
  dynamic: true, duration: end_of_turn}]}
  （alias dmr12-021 / dmr12-021m）
- dmx19-s38 仰天無双 鬼セブン「勝」: static
  {affects: {zone: shield, owner: you, filter:
  {types: [creature], cost_ge: 7}}, mod: {grant:
  [s_trigger]}} ＋ trigger {when: {event: attack,
  subject: self}, effect: [may [choose {select:
  {zone: shield, owner: you, chooser: opp,
  count: 1}, as: s}, move {select: {ref: s,
  count: all}, to: hand, reason: break}]]}
  （alias dmr07-s04）。攻撃条項の部品は dm23ex3-tr06
  の choose {chooser: opp} ＋ move {to: hand,
  reason: break}。「選ばせてもよい」の may は
  文面どおり選択ごと包む（ライオネル形は choose の
  後に may [move] を置く）。シールドを手札に加える
  move は自動で宣言窓（113.6）を通るため
  「その S・トリガーを使ってもよい」は追加の形が
  要らない。

proto: T1243（dmx11-003 型）/ T1244（dmx18-024 型）/
T1245（dmx19-s38 型）。判別役: T1246（火ハンター・
コスト5＝得る）/ T1247（火ハンター・コスト6＝
コスト超過）/ T1248（水ハンター・コスト5＝文明
違い）/ T1249（火・コスト5・非ハンター＝種族違い）/
T1250（コスト7クリーチャー＝得る）/ T1251（コスト6
クリーチャー＝届かない）/ T1252（コスト7呪文＝
種別違い）/ T1107・T005（攻撃役。T1107 は
自ターン破壊対照の相討ち相手も兼ねる）/ T001（盾役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    DefError, load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME_A = "ガイアール・ディエス"
TEXT_A = ("スピードアタッカー(このクリーチャーは召喚酔いしない)\n"
          "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)\n"
          "自分の手札に加えるシールドカードが、コスト５以下の火の"
          "ハンターであれば、そのカードは「S・トリガー」を得る。")
STATIC_A = {"kind": "static",
            "affects": {"zone": "shield", "owner": "you",
                        "filter": {"civs": ["fire"],
                                   "races": ["ハンター"],
                                   "cost_le": 5}},
            "mod": {"grant": ["s_trigger"]}}
FORM_A = {"id": "dmx11-003", "name": NAME_A,
          "types": ["creature"], "civs": ["fire"],
          "cost": 7, "power": 6000,
          "races": ["レッド・コマンド・ドラゴン", "ハンター"],
          "mana": 1, "text": TEXT_A,
          "keywords": ["speed_attacker", "double_breaker"],
          "abilities": [STATIC_A]}

NAME_B = "純白の翼 キグナシオン"
TEXT_B = ("ブロッカー（相手クリーチャーが攻撃する時、このクリーチャーを"
          "タップして、その攻撃を阻止してもよい。その後、その相手"
          "クリーチャーとバトルする）\n"
          "このクリーチャーは、相手プレイヤーを攻撃できない。\n"
          "相手のターン中に、このクリーチャーが破壊された時、そのターン"
          "自分が手札に加えるシールドカードはすべて「S・トリガー」を得る。")
TRIGGER_B = {"kind": "trigger",
             "when": {"event": "move", "to": "graveyard",
                      "reason": "destroy", "subject": "self"},
             "if": {"is_turn": "opp"},
             "effect": [{"op": "modify",
                         "select": {"zone": "shield", "owner": "you",
                                    "count": "all"},
                         "mod": {"grant": ["s_trigger"]},
                         "dynamic": True,
                         "duration": "end_of_turn"}]}
FORM_B = {"id": "dmx18-024", "name": NAME_B,
          "types": ["creature"], "civs": ["light"],
          "cost": 2, "power": 2000,
          "races": ["ジャスティス・ウイング"],
          "mana": 1, "text": TEXT_B,
          "keywords": ["blocker", "cannot_attack_player"],
          "abilities": [TRIGGER_B]}

NAME_C = "仰天無双 鬼セブン「勝」"
TEXT_C = ("自分の手札に加える、コスト７以上のクリーチャーである"
          "シールドカードはすべて、「S・トリガー」を得る。"
          "このクリーチャーが攻撃する時、自分のシールドをひとつ"
          "相手に選ばせてもよい。そのシールドを自分の手札に加える。"
          "（その「S・トリガー」を使ってもよい）W・ブレイカー")
STATIC_C = {"kind": "static",
            "affects": {"zone": "shield", "owner": "you",
                        "filter": {"types": ["creature"],
                                   "cost_ge": 7}},
            "mod": {"grant": ["s_trigger"]}}
TRIGGER_C = {"kind": "trigger",
             "when": {"event": "attack", "subject": "self"},
             "effect": [{"op": "may",
                         "body": [
                             {"op": "choose",
                              "select": {"zone": "shield",
                                         "owner": "you",
                                         "chooser": "opp",
                                         "count": 1},
                              "as": "s"},
                             {"op": "move",
                              "select": {"ref": "s", "count": "all"},
                              "to": "hand", "reason": "break"}]}]}
FORM_C = {"id": "dmx19-s38", "name": NAME_C,
          "types": ["creature"], "civs": ["fire"],
          "cost": 6, "power": 6000,
          "races": ["レッド・コマンド・ドラゴン", "ハンター",
                    "エイリアン"],
          "mana": 1, "text": TEXT_C,
          "keywords": ["double_breaker"],
          "abilities": [STATIC_C, TRIGGER_C]}

FORMS = (("T1243", FORM_A), ("T1244", FORM_B), ("T1245", FORM_C))


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.cdef(c).id for c in e.bz_tops(p))
    return sorted(e.cdef(c).id for c in e.zlist(zone, p))


def _find(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _play(e, attacks=(), blocks=(), breaks=(), may=None,
          opp_pick=None, use_strigger=False, until=None):
    """計画どおりに判断へ答える汎用ドライバ（第449弾の
    _drive を一般化）。attacks は (player, 攻撃キーの
    完全形, min_turn)、blocks はブロッカーの defn、
    breaks はブレイク判断ごとの盾 defn の列、
    opp_pick は相手が選ぶ自分の盾の defn。
    declare_strigger の判断ログを返す。"""
    log = []
    attacks = list(attacks)
    blocks = list(blocks)
    breaks = list(breaks)
    for _ in range(3000):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        player = d.get("player")
        if kind == "attack" and attacks \
                and player == attacks[0][0] \
                and e.s.turn >= attacks[0][2]:
            hit = [i for i, k in enumerate(keys)
                   if k == attacks[0][1]]
            if hit:
                attacks.pop(0)
                e.answer([hit[0]])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            done = False
            for b in list(blocks):
                hit = [i for i, k in enumerate(keys) if b in k]
                if hit:
                    blocks.remove(b)
                    e.answer([hit[0]])
                    done = True
                    break
            if not done:
                if "no_block" in keys:
                    e.answer([keys.index("no_block")])
                else:
                    e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_shields" and breaks:
            shields = e.zlist("shield", 1 - player)
            want = list(breaks.pop(0))
            idx = []
            for i, c in enumerate(shields):
                if e.cdef(c).id in want:
                    idx.append(i)
                    want.remove(e.cdef(c).id)
            e.answer(idx)
        elif kind == "yes_no" and may is not None:
            e.answer([keys.index("yes" if may else "no")])
        elif kind == "choose_cards" and opp_pick is not None:
            shields = e.zlist("shield", 1 - player)
            idx = next(i for i, c in enumerate(shields)
                       if e.cdef(c).id == opp_pick)
            opp_pick = None
            e.answer([idx])
        elif kind == "declare_strigger":
            log.append((kind, player, keys))
            e.answer(list(range(len(keys))) if use_strigger else [])
        elif kind == "declare_sback":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if until is not None and until(e, log):
            break
    return log


# ---------- parse / validation ----------

def test_pilot451_proto_parse(rules):
    for tid, form in FORMS:
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            assert c[k] == form[k], (tid, k)
        d = rules.cards[tid]
        assert d.name == form["name"]
        for ab in form["abilities"]:
            assert ab in d.abilities, (tid, ab)
    for tid in ("T1246", "T1247", "T1248", "T1249", "T1250",
                "T1251", "T1252", "T1107", "T005", "T1105", "T001"):
        parse_card(proto_card(tid), TABLES)


def test_pilot451_form_raw_parse():
    for _, form in FORMS:
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.name == form["name"]
        for ab in form["abilities"]:
            assert ab in d.abilities


def test_pilot451_def_errors():
    bad_zone = copy.deepcopy(FORM_A)
    bad_zone["abilities"][0]["affects"]["zone"] = "nowhere"
    bad_grant = copy.deepcopy(FORM_A)
    bad_grant["abilities"][0]["mod"] = {"grant": ["explode"]}
    bad_event = copy.deepcopy(FORM_B)
    bad_event["abilities"][0]["when"]["event"] = "movee"
    bad_op = copy.deepcopy(FORM_C)
    bad_op["abilities"][1]["effect"][0]["body"][0]["op"] = "choosee"
    for bad in (bad_zone, bad_grant, bad_event, bad_op):
        with pytest.raises(DefError):
            parse_card(bad, TABLES)


# ---------- 特性レベル（常在型の付与範囲） ----------

def test_chars_gariel_grants_only_matching(rules):
    """dmx11-003 型: 火・ハンター・コスト5以下の盾だけが
    S・トリガーを得る。コスト超過／文明違い／種族違いは
    得ない。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["T1243"],
                "shield": ["T1246", "T1247", "T1248", "T1249",
                           "T001"]})
    for defn, granted in (("T1246", True), ("T1247", False),
                          ("T1248", False), ("T1249", False),
                          ("T001", False)):
        ch = e.chars(_find(e, "shield", 1, defn))
        assert ("s_trigger" in ch["allow"]) is granted, defn
        assert ("s_trigger" in ch["keywords"]) is granted, defn


def test_chars_gariel_own_shields_only(rules):
    """affects は owner: you のため、相手の盾には及ばない。"""
    e = _build(rules, {"bz": ["T1107"], "shield": ["T1246"]},
               {"bz": ["T1243"], "shield": ["T001"]})
    ch = e.chars(_find(e, "shield", 0, "T1246"))
    assert "s_trigger" not in ch["allow"]


def test_chars_oniseven_grants_only_matching(rules):
    """dmx19-s38 型: コスト7以上のクリーチャーの盾だけが
    得る。コスト6クリーチャー／コスト7呪文は得ない。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["T1245"],
                "shield": ["T1250", "T1251", "T1252", "T001"]})
    for defn, granted in (("T1250", True), ("T1251", False),
                          ("T1252", False), ("T001", False)):
        ch = e.chars(_find(e, "shield", 1, defn))
        assert ("s_trigger" in ch["allow"]) is granted, defn
        assert ("s_trigger" in ch["keywords"]) is granted, defn


# ---------- 実挙動（宣言窓） ----------

def test_gariel_break_matching_declares(rules):
    """判別: 付与された盾（火ハンター・コスト5）が
    ブレイクされると宣言判断が出て、使えば召喚される。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["T1243"],
                "shield": ["T1246", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1107:player", 0)], breaks=[["T1246"]],
                use_strigger=True,
                until=lambda e, log: "T1246" in _defns(e, "bz", 1))
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 1 and "strigger:T1246" in st[0][2]
    assert "T1246" in _defns(e, "bz", 1)


def test_gariel_break_nonmatching_no_declare(rules):
    """対照: コスト6の火ハンター盾は付与されず、宣言判断は
    出ずに手札へ行く。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["T1243"],
                "shield": ["T1247", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1107:player", 0)], breaks=[["T1247"]],
                use_strigger=True,
                until=lambda e, log: "T1247" in _defns(e, "hand", 1))
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert "T1247" in _defns(e, "hand", 1)


def test_kigunashion_destroyed_on_opp_turn_grants(rules):
    """判別: 相手ターンにブロックで破壊されると、その
    ターンの付与が働き、S・トリガーを持たない盾でも
    宣言できる（使えば召喚される）。"""
    e = _build(rules, {"bz": ["T005", "T1107"]},
               {"bz": ["T1244"],
                "shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T005:player", 0), (0, "attack:T1107:player", 0)],
                blocks=["T1244"], breaks=[["T001"]],
                use_strigger=True,
                until=lambda e, log: "T001" in _defns(e, "bz", 1))
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 1 and "strigger:T001" in st[0][2]
    assert "T1244" in _defns(e, "graveyard", 1)
    assert "T001" in _defns(e, "bz", 1)


def test_kigunashion_destroyed_on_own_turn_no_grant(rules):
    """対照: 自分のターンに破壊されても（if {is_turn:
    opp} が不成立）付与は働かず、宣言判断は出ない。
    T1244 は cannot_attack_player のためプレイヤーを
    攻撃できない。相手ターンにタップした T1107 へ
    攻撃して相討ち（2000 vs 2000）で自ターン破壊を
    再現する。"""
    e = _build(rules, {"bz": ["T1107", "T005"]},
               {"bz": ["T1244"],
                "shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1107:player", 0),
                            (1, "attack:T1244:T1107", 0),
                            (0, "attack:T005:player", 0)],
                breaks=[["T001"], ["T001", "T001"]],
                use_strigger=True,
                until=lambda e, log:
                    "T1244" in _defns(e, "graveyard", 1)
                    and len(e.zlist("shield", 1)) == 0)
    assert "T1244" in _defns(e, "graveyard", 1)
    assert "T1107" in _defns(e, "graveyard", 0)
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert _defns(e, "hand", 1).count("T001") == 3


def test_kigunashion_grant_expires_end_of_turn(rules):
    """対照（期間）: 相手ターンに破壊されても、その
    ターン中にブレイクされなければ付与は切れ、次の
    相手ターンのブレイクでは宣言できない。"""
    e = _build(rules, {"bz": ["T005", "T1107"]},
               {"bz": ["T1244"],
                "shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T005:player", 0), (0, "attack:T1107:player", 3)],
                blocks=["T1244"], breaks=[["T001"]],
                use_strigger=True,
                until=lambda e, log: "T001" in _defns(e, "hand", 1))
    assert "T1244" in _defns(e, "graveyard", 1)
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert "T001" in _defns(e, "hand", 1)


def test_oniseven_attack_clause(rules):
    """判別: 攻撃時、相手が選んだ自分の盾が手札に加わり、
    付与（コスト7クリーチャー）により宣言窓が開く。
    宣言しなければ手札に残り、攻撃は続く（W・ブレイカー
    で相手の盾は2枚減る）。"""
    e = _build(rules, {"bz": ["T1245"],
                       "shield": ["T1250", "T001", "T001"]},
               {"shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1245:player", 0)], may=True,
                opp_pick="T1250", use_strigger=False,
                until=lambda e, log:
                    "T1250" in _defns(e, "hand", 0)
                    and len(e.zlist("shield", 1)) == 1)
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 0 and "strigger:T1250" in st[0][2]
    assert "T1250" in _defns(e, "hand", 0)
    assert len(e.zlist("shield", 0)) == 2
    assert len(e.zlist("shield", 1)) == 1


def test_oniseven_attack_clause_decline(rules):
    """対照: 「選ばせてもよい」を断ると選択自体が起きず、
    自分の盾は減らない（攻撃のブレイクだけが進む）。"""
    e = _build(rules, {"bz": ["T1245"],
                       "shield": ["T1250", "T001", "T001"]},
               {"shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1245:player", 0)], may=False,
                use_strigger=False,
                until=lambda e, log: len(e.zlist("shield", 1)) == 1)
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert len(e.zlist("shield", 0)) == 3
    assert len(e.zlist("shield", 1)) == 1
