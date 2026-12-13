"""語彙パイロット第515弾:
hand_trigger_free_cast（手札にある間の誘発で
自分自身を無料で使う、pure 2件全件）—
手札ゾーン誘発（zone: hand）の確立＋
式 entered への filter の追加（defs /
selectors / schema）。

gap 名 hand_trigger_free_cast と partial の
注記「手札にある間の誘発的な無料使用／出現を
表す語彙が無い」は、発生源ゾーンの指定
（zone: hand。第512弾ノシーレの zone:
graveyard と同型）と自己参照の使用
（play_free {ref: self}／move {ref: self}
reason: put。第502弾バトライオウDXの
手札ゾーン attack 誘発が先例）までは確立
済みで、残る新規点は C・T・7 の条件
「このターン自分の同名が出ていなければ」を
数える術だけだった:

- entered は従来 {owner, other} のみで、
  出したクリーチャーを特性で絞れなかった。
  filter を追加する（defs の検証＋
  selectors の評価。filter の値は式で書け、
  {name: {name_of: self}} で同名を数える）。
  schema.py の entered にも filter を足し、
  card.schema.json を再生成した（差分3行）。

対象は pure 2件全件:
- dm24ex3-058 ♪楽楽楽 楽楽楽楽 楽楽楽
  （水 / コスト6呪文、proto T1386 型、
  alias dm24rp3-038 は独立 rejects 行なし）。
  「自分のコスト6以上のクリーチャーが
  召喚によって出た時」は when {event: move,
  to: bz, subject: {owner: you, filter:
  {types: [creature], cost_ge: 6}},
  reason: summon}、「マナゾーンに水文明が
  あれば」は if {exists: {zone: mana,
  owner: you, filter: {civs: [water]}}}、
  無料で唱えるのは may [play_free
  {select: {ref: self}}]（112.3g で
  唱えたことになる）。本体の「相手は
  それを山札の上か下に置く」は第96弾の
  確立形（choose as: t ＋ may {player: opp,
  body: [move position: top],
  else: [move position: bottom]}）。
- dm24ex4-071 爆裂英雄 C・T・７
  （火 / コスト7 / パワー7000、proto
  T1387 型、alias dm24ex4-pr031 は独立
  rejects 行なし）。when {event: attack,
  subject: {owner: you, filter:
  {types: [creature]}}}（自分のクリーチャー
  の攻撃。第502弾アラシの opp 版と同型）＋
  if {all: [{cmp: [{drew: {owner: you}},
  ">=", 7]}, {cmp: [{entered: {owner: you,
  filter: {name: {name_of: self}}}},
  "==", 0]}]} ＋ may [move {select:
  {ref: self}, to: bz, reason: put}]
  （「出す」は召喚ではないため第536弾の
  教訓どおり move reason: put）。

対象・alias とも real.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測）。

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


def _settle_to_main(e):
    """チャージまで進めてメインの決定を返す（パイロット512の作法。#647 で消えた pilot513 から移した）。"""
    d = e.advance()
    for _ in range(60):
        if d is None:
            raise AssertionError("ゲームが終わった")
        if d["kind"] == "main":
            return d
        if d["kind"] in ("attack", "charge"):
            e.answer([[o["key"] for o in d["options"]].index("pass")])
        else:
            e.answer([0])
        d = e.advance()
    raise AssertionError("main に届かない")

TABLES = load_tables()

ABILITY_1386 = {
    "kind": "trigger", "zone": "hand",
    "when": {"event": "move", "to": "bz",
             "subject": {"owner": "you",
                         "filter": {"types": ["creature"],
                                    "cost_ge": 6}},
             "reason": "summon"},
    "if": {"exists": {"zone": "mana", "owner": "you",
                      "filter": {"civs": ["water"]}}},
    "effect": [{"op": "may", "body": [
        {"op": "play_free",
         "select": {"ref": "self", "count": 1}}]}]}

SPELL_1386 = [
    {"op": "choose",
     "select": {"zone": "bz", "owner": "opp",
                "filter": {"types": ["creature"]}, "count": 1},
     "as": "t"},
    {"op": "may", "player": "opp",
     "body": [{"op": "move", "select": {"ref": "t"},
               "to": "deck", "position": "top",
               "reason": "put"}],
     "else": [{"op": "move", "select": {"ref": "t"},
               "to": "deck", "position": "bottom",
               "reason": "put"}]}]

FORM_1386 = {
    "id": "T1386", "name": "♪楽楽楽 楽楽楽楽 楽楽楽型",
    "types": ["spell"], "civs": ["water"], "cost": 6,
    "races": ["マジック・ソング"], "mana": 1,
    "keywords": ["s_trigger"],
    "abilities": [ABILITY_1386], "spell": SPELL_1386}

ABILITY_1387 = {
    "kind": "trigger", "zone": "hand",
    "when": {"event": "attack",
             "subject": {"owner": "you",
                         "filter": {"types": ["creature"]}}},
    "if": {"all": [
        {"cmp": [{"drew": {"owner": "you"}}, ">=", 7]},
        {"cmp": [{"entered": {"owner": "you",
                              "filter": {"name": {"name_of": "self"}}}},
                 "==", 0]}]},
    "effect": [{"op": "may", "body": [
        {"op": "move", "select": {"ref": "self"},
         "to": "bz", "reason": "put"}]}]}

FORM_1387 = {
    "id": "T1387", "name": "爆裂英雄 C・T・７型",
    "types": ["creature"], "civs": ["fire"], "cost": 7,
    "power": 7000, "races": ["マジック・フレイム・コマンド"],
    "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [ABILITY_1387]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot515_proto_parse(rules):
    c = proto_card("T1386")
    for k in ("name", "types", "civs", "cost", "races", "mana",
              "keywords", "abilities", "spell"):
        assert c[k] == FORM_1386[k], ("T1386", k)
    d = rules.cards["T1386"]
    assert d.abilities[-1] == ABILITY_1386
    assert d.spell == SPELL_1386
    c = proto_card("T1387")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "keywords", "abilities"):
        assert c[k] == FORM_1387[k], ("T1387", k)
    d = rules.cards["T1387"]
    assert d.abilities[-1] == ABILITY_1387


def test_pilot515_forms_raw_parse():
    d = parse_card(copy.deepcopy(FORM_1386), TABLES)
    assert d.abilities[-1] == ABILITY_1386
    assert d.spell == SPELL_1386
    d = parse_card(copy.deepcopy(FORM_1387), TABLES)
    assert d.abilities[-1] == ABILITY_1387


def test_pilot515_forms_match_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1386, FORM_1387):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, (form["id"], [str(e)[:200] for e in errs])


def test_pilot515_invalid_forms():
    bad = copy.deepcopy(FORM_1387)
    bad["abilities"][0]["if"]["all"][1]["cmp"][0]["entered"]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1387)
    bad["abilities"][0]["if"]["all"][1]["cmp"][0]["entered"]["filter"] = \
        {"bogus_key": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1386)
    bad["abilities"][0]["zone"] = "nowhere"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, play=None, attack=None, yes_plan=(), choose_defn=None,
           stop=None, limit=400):
    """play で出し、attack（defn）でプレイヤーを
    攻撃するまで進める。yes_no は出現順に
    yes_plan で答え、出た回数を返す。
    choose_cards は choose_defn のカードを選ぶ。"""
    state = {"yes_no": 0}
    for _ in range(limit):
        was_played = state.get("played")
        was_attacked = state.get("attacked")
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if play and not state.get("played") and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            state["played"] = True
        elif attack and not state.get("attacked") \
                and kind == "attack" \
                and f"attack:{attack}:player" in keys:
            e.answer([keys.index(f"attack:{attack}:player")])
            state["attacked"] = True
        elif kind == "yes_no":
            want = yes_plan[state["yes_no"]] \
                if state["yes_no"] < len(yes_plan) else True
            state["yes_no"] += 1
            e.answer([keys.index("yes" if want else "no")])
        elif kind == "choose_cards" and choose_defn:
            hit = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == choose_defn]
            assert hit, [e.s.cards[o["cid"]].defn
                         for o in d["options"]]
            e.answer(hit[:max(d.get("min", 1), 1)])
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind in ("main", "charge"):
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break   # 目標状態に達したら、その場で止める
        if play and was_played and kind == "main":
            break
        if attack and was_attacked and kind in ("main", "charge"):
            break
    return state


def test_pilot515_t1386_casts_free_on_big_summon(rules):
    """楽楽楽型: マナに水があり、コスト7の
    クリーチャーを召喚すると手札から無料で
    唱えられ、相手のクリーチャーは相手の
    選択で山札の上へ行く（相手の最初の
    ドローでそのカードが手札に来ることで
    確認する。本体の choose は候補が1枚
    だけなので決定が出ず自動で進む）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1386", "T142"],
               "mana": ["T079"] + ["T001"] * 6,
               "shield": ["T001"]},
        "p1": {"bz": ["T001"], "shield": ["T001"],
               "deck": ["T005"] * 10},
        "seed": 31})
    target = e.zlist("bz", 1)[0]
    st = _drive(e, play="T142", yes_plan=(True, True),
                stop=lambda e: e.s.cards[target].zone == "hand")
    assert st.get("played")
    assert st["yes_no"] == 2          # 誘発の may と相手の上か下
    assert _in_zone(e, "graveyard", 0, "T1386")   # 唱えて墓地へ
    assert e.s.cards[target].zone == "hand"       # 上に置かれ、引かれた
    assert e.s.cards[target].controller == 1
    assert not _in_zone(e, "bz", 1, "T001")


def test_pilot515_t1386_no_water_mana_no_trigger(rules):
    """対照: マナゾーンに水文明が無ければ
    誘発は提示されない。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1386", "T142"],
               "mana": ["T001"] * 7,
               "shield": ["T001"]},
        "p1": {"bz": ["T001"], "shield": ["T001"],
               "deck": ["T005"] * 10},
        "seed": 32})
    st = _drive(e, play="T142", yes_plan=(), choose_defn="T001")
    assert st.get("played")
    assert st["yes_no"] == 0
    assert _in_zone(e, "hand", 0, "T1386")        # 手札に残る
    assert _in_zone(e, "bz", 1, "T001")


def test_pilot515_t1387_enters_on_attack_after_drawing7(rules):
    """C・T・７型: このターン7枚引いた状態で
    自分のクリーチャーが攻撃すると、手札から
    出してもよいと提示され、場に出る。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1387"], "bz": ["T005"],
               "mana": ["T001"] * 3, "shield": ["T001"]},
        "p1": {"shield": ["T001"]},
        "seed": 33})
    _settle_to_main(e)
    e.s.turn_counters["drew:0"] = 7
    st = _drive(e, attack="T005", yes_plan=(True,),
                stop=lambda e: _in_zone(e, "bz", 0, "T1387"))
    assert st.get("attacked")
    assert st["yes_no"] == 1
    assert _in_zone(e, "bz", 0, "T1387")
    assert not _in_zone(e, "hand", 0, "T1387")


def test_pilot515_t1387_only6_drawn_no_trigger(rules):
    """対照: 6枚しか引いていなければ
    提示されない（drew 条件）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1387"], "bz": ["T005"],
               "mana": ["T001"] * 3, "shield": ["T001"]},
        "p1": {"shield": ["T001"]},
        "seed": 34})
    _settle_to_main(e)
    e.s.turn_counters["drew:0"] = 6
    st = _drive(e, attack="T005", yes_plan=(True,))
    assert st.get("attacked")
    assert st["yes_no"] == 0
    assert _in_zone(e, "hand", 0, "T1387")


def test_pilot515_t1387_same_name_already_entered_no_trigger(rules):
    """対照: このターン同名が既に出ていれば、
    7枚引いて攻撃しても2枚目は提示されない
    （entered の filter が同名を数える）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1387", "T1387"],
               "mana": ["T005"] + ["T001"] * 6,
               "shield": ["T001"]},
        "p1": {"shield": ["T001"]},
        "seed": 35})
    _settle_to_main(e)
    e.s.turn_counters["drew:0"] = 7
    st = _drive(e, play="T1387", attack="T1387",
                yes_plan=(True,))
    assert st.get("played") and st.get("attacked")
    assert st["yes_no"] == 0
    assert _in_zone(e, "hand", 0, "T1387")   # 2枚目は手札に残る
