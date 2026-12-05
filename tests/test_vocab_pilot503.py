"""語彙パイロット第503弾:
reveal_until_spells_free_cast（呪文が出る
まで山札を表向きにし、その呪文をコストを
支払わずに唱える、pure 2件全件）— ドリフト
（op reveal_until＋shuffle＋play_free）。

gap 名 reveal_until_spells_free_cast と
partial の注記「反復公開と、その呪文の
無料詠唱を表す語彙が無い」は古い記録で、
op reveal_until（「〜が出るまで表向きに
する」。第181弾で limit を追加、登録先例
多数）が確立済みだった:

- キリコ３の「呪文が3枚出るまで表向きに
  する」は reveal_until {filter:
  {types: [spell]}, count: 3, as: spells}。
  前段の「手札をすべて好きな順序で山札の
  下に置く」は move {select: {zone: hand,
  count: all}, to: deck, position: bottom,
  order: choose}、「呪文以外のカードを
  すべて山札に加えてシャッフル」は公開
  カードが山札に残る reveal_until の仕様上
  shuffle {player: you} のみ（行き先は
  後続 op が決める、という op の作法）、
  「その3枚の呪文をコストを支払わずに
  唱える」は play_free {select:
  {ref: spells}}。
- ビダダ魔ンの攻撃時処理は reveal_until
  {player: opp, filter: {types: [spell]},
  count: 1, as: sp} → move {select:
  {ref: sp}, to: graveyard, reason: put}
  （相手はその呪文を墓地に置く）→
  shuffle {player: opp} → play_free
  {select: {ref: sp}}（自分が唱え、
  解決後は持ち主の墓地に置かれる＝
  play_free の既定の解決先）。
- キリコ３の進化元「水のドラゴン」は
  evolve_from {civs: [water],
  race_has: ドラゴン}（登録先例
  dm 系の闇版と同型）。partial の
  evolve_from {races: [ドラゴン]} は
  文明条件が落ちていたため公式行に
  合わせて補完した。名前は公式行の
  全角「キリコ３」（partial は半角3）。

対象は pure 2件全件:
- dm22ex1-005 甲型龍帝式 キリコ３
  （水 / コスト8 / パワー13000 /
  クリスタル・コマンド・ドラゴン、
  proto T1365 型、alias dmx17-s01 は
  独立した rejects 行なし）
- dmex13-003 不可思議 ビダダ魔ン
  （水/闇 / コスト7 / パワー9000 /
  デーモン・コマンド, チーム零、
  proto T1366 型、alias 無し。
  ムゲンクライムは partial の
  mugen_climb をそのまま採用）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測。
canon は両件とも自身と一致することも
確認済み）。

センサス（rejects 1,769件）: pure 1,623件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_KIRIKO = {
    "id": "dm22ex1-005", "name": "甲型龍帝式 キリコ３",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 8, "power": 13000,
    "races": ["クリスタル・コマンド・ドラゴン"],
    "mana": 1,
    "evolve_from": {"civs": ["water"], "race_has": "ドラゴン"},
    "text": ("進化：水のドラゴン１体の上に置く。\n"
             "T・ブレイカー\n"
             "このクリーチャーが出た時、自分の手札をすべて、好きな順序で山札の下に置く。その後、自分の山札の上から、呪文が３枚出るまで、カードを表向きにする。こうして表向きにした、呪文以外のカードをすべて山札に加えてシャッフルし、その後、その３枚の呪文をコストを支払わずに唱える。"),
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "hand", "owner": "you",
                         "count": "all"},
              "to": "deck", "position": "bottom",
              "order": "choose", "reason": "put"},
             {"op": "reveal_until",
              "filter": {"types": ["spell"]},
              "count": 3, "as": "spells"},
             {"op": "shuffle", "player": "you"},
             {"op": "play_free",
              "select": {"ref": "spells"}}]}]}

FORM_BIDADA = {
    "id": "dmex13-003", "name": "不可思議 ビダダ魔ン",
    "types": ["creature"], "civs": ["water", "darkness"],
    "cost": 7, "power": 9000,
    "races": ["デーモン・コマンド", "チーム零"],
    "mana": 1,
    "mugen_climb": {"tap": 3, "cost": 3,
                    "civs": ["water", "darkness"]},
    "text": ("ムゲンクライム ３（自分のクリーチャーを３体タップし、 [wd03]支払って、このクリーチャーを自分の手札または墓地から召喚してもよい）\n"
             "W・ブレイカー\n"
             "このクリーチャーが攻撃する時、相手は自身の山札の上から呪文が出るまでカードを表向きにする。相手はその呪文を墓地に置き、その後、山札をシャッフルする。自分がその呪文をコストを支払わずに唱え、持ち主の墓地に置く。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "reveal_until", "player": "opp",
              "filter": {"types": ["spell"]},
              "count": 1, "as": "sp"},
             {"op": "move",
              "select": {"ref": "sp"},
              "to": "graveyard", "reason": "put"},
             {"op": "shuffle", "player": "opp"},
             {"op": "play_free",
              "select": {"ref": "sp"}}]}]}

FORMS = {"dm22ex1-005": FORM_KIRIKO, "dmex13-003": FORM_BIDADA}
PROTO_OF = {"dm22ex1-005": "T1365", "dmex13-003": "T1366"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _drive(e, play=None, attack=None, stop=None, limit=4000):
    state = {"seen": []}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return state
        state["seen"].append(d["kind"])
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not state.get("played") and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            state["played"] = True
        elif attack and not state.get("attacked") \
                and kind == "attack" \
                and f"attack:{attack}:player" in keys:
            e.answer([keys.index(f"attack:{attack}:player")])
            state["attacked"] = True
        elif kind in ("choose_cards", "order"):
            e.answer(list(range(d.get("max", d.get("min", 0)))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return state
    raise AssertionError("limit reached")


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


# ---------- parse / validation ----------

def test_pilot503_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "evolve_from", "mugen_climb",
                  "text", "keywords", "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot503_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot503_invalid_forms():
    bad = copy.deepcopy(FORM_KIRIKO)
    bad["abilities"][0]["effect"][1]["count"] = "three"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_BIDADA)
    bad["abilities"][0]["effect"][0]["player"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot503_kiriko_reveals_and_casts_three_spells(rules):
    """キリコ型: 出た時、手札をすべて山札の下に
    置き、呪文が3枚出るまで公開し、その3枚を
    無料で唱える。山札上は [T003（2枚引く）,
    T001, T003, T012（相手が1枚引く）] で、
    唱えた呪文は自分の墓地に置かれ、手札に
    あった T008 は山札に戻る。"""
    e = _build(rules,
               {"hand": ["T1365", "T008"], "mana": ["T010"] * 8,
                "bz": ["T063"],
                "deck": ["T003", "T001", "T003", "T012"]
                + ["T001"] * 11},
               {"deck": ["T001"] * 15})
    st = _drive(e, play="T1365",
                stop=lambda e: len(_zone_defns(e, "graveyard", 0)) >= 3)
    assert st.get("played")
    gy = _zone_defns(e, "graveyard", 0)
    assert sorted(gy) == ["T003", "T003", "T012"], gy
    assert "T008" in _zone_defns(e, "deck", 0)
    assert "T008" not in _zone_defns(e, "hand", 0)
    # T003×2 で4枚引き、T012 は相手が引く（自分の手札は増えない）
    assert len(_zone_defns(e, "hand", 0)) == 4


def test_pilot503_bidada_casts_opponents_revealed_spell(rules):
    """ビダダ型: 攻撃する時、相手は呪文が出る
    まで公開する（T001 の次に T003）。その
    呪文は相手の墓地に置かれ、シャッフルの後、
    自分が無料で唱える（T003: 自分が2枚引く）。
    唱えた呪文は持ち主（相手）の墓地に残る。"""
    e = _build(rules,
               {"bz": ["T1366"], "deck": ["T001"] * 15},
               {"deck": ["T001", "T003"] + ["T001"] * 13})
    hand_before = len(_zone_defns(e, "hand", 0))
    st = _drive(e, attack="T1366",
                stop=lambda e: len(_zone_defns(e, "hand", 0))
                >= hand_before + 2)
    assert st.get("attacked")
    assert "T003" in _zone_defns(e, "graveyard", 1)
    assert len(_zone_defns(e, "hand", 0)) == hand_before + 2
    assert "T003" not in _zone_defns(e, "deck", 1)
