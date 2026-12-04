"""語彙パイロット第494弾: face_down_mana
（裏向きのマナゾーンのカード、pure
2件全件）— ドリフト（move の
face_down: true＋裏向きマナの count）。

gap 名 face_down_mana と partial の
注記「裏向きでマナに置く処理／裏向きの
カードを数える語彙が無い」は古い記録で、
部品はすべて確立済みだった:

- 「自分の手札を１枚裏向きにして
  マナゾーンに置いてもよい」は
  may [move {select: {zone: hand,
  owner: you, count: 1}, to: mana,
  reason: put, face_down: true}]
  （第128弾。dm23ex3-048 の山札からの
  形と同形）。
- ニャハンの離れた時の回収は filter の
  any_of [{race_has: オラクル},
  {race_has: アンノウン},
  {race_has: ゼニス}]。
- バアルの G・ゼロは free_if
  {cmp: [{count: {zone: mana,
  owner: you, filter: {face_down: true}}},
  >=, 5]}（裏向きマナの count は
  第128弾・第145弾で確立）。
- 「出たターンに相手プレイヤーを
  攻撃できる」は static {affects:
  {ref: self}, mod: {allow:
  [attack_player]}}（dm26sd1-n009 の
  先例）。墓地回収は any_of
  [{race_has: ゼニス}, {colorless: true}]。

対象は pure 2件全件:
- dm26ex2-pr009 策士のシダン ニャハン
  （proto T1348 型、alias dm24bd6-008 /
  dm26ex2-pr009cho / promoy24-086 は
  独立行なし）
- dm26rp1-sp001 「奇妙」の頂天
  クリス=バアル（proto T1349 型、alias
  dm24sp2-002 / dm24sp2-td02 は独立行
  なし）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測）。

センサス（rejects 1,787件）: pure
1,641件 / multi 128件 / 空 gaps 18件。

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

TEXT_N = ("{GS} G・ストライク\n"
          "このクリーチャーが出た時、自分の手札を１枚"
          "裏向きにしてマナゾーンに置いてもよい。\n"
          "このクリーチャーが離れた時、種族にオラクル、"
          "アンノウン、またはゼニスを持つカードを１枚、"
          "自分のマナゾーンから手札に戻してもよい。")
TEXT_B = ("G・ゼロ：自分のマナゾーンに裏向きのカードが"
          "５枚以上あれば、このクリーチャーをコストを"
          "支払わずに召喚してもよい。\n"
          "T・ブレイカー\n"
          "このクリーチャーは、出たターンに相手プレイヤーを"
          "攻撃できる。\n"
          "このクリーチャーが出た時、ゼニス・カードまたは"
          "無色カードを１枚、自分の墓地から手札に戻す。")

FORM_NYAHAN = {
    "id": "dm26ex2-pr009", "name": "策士のシダン ニャハン",
    "types": ["creature"],
    "civs": [],
    "cost": 2, "power": 2222,
    "races": ["オラクル・セレス"],
    "mana": 1,
    "text": TEXT_N,
    "keywords": ["g_strike"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "hand", "owner": "you",
                             "count": 1},
                  "to": "mana", "reason": "put",
                  "face_down": True}]}]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz",
                  "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "mana", "owner": "you",
                             "count": 1,
                             "filter": {"any_of": [
                                 {"race_has": "オラクル"},
                                 {"race_has": "アンノウン"},
                                 {"race_has": "ゼニス"}]}},
                  "to": "hand", "reason": "return"}]}]}]}

FORM_BAAL = {
    "id": "dm26rp1-sp001", "name": "「奇妙」の頂天 クリス=バアル",
    "types": ["creature"],
    "civs": [],
    "cost": 10, "power": 17371,
    "races": ["ゼニス・セレス"],
    "mana": 1,
    "text": TEXT_B,
    "free_if": {"cmp": [
        {"count": {"zone": "mana", "owner": "you",
                   "filter": {"face_down": True}}},
        ">=", 5]},
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "static", "affects": {"ref": "self"},
         "mod": {"allow": ["attack_player"]}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "graveyard", "owner": "you",
                         "count": 1,
                         "filter": {"any_of": [
                             {"race_has": "ゼニス"},
                             {"colorless": True}]}},
              "to": "hand", "reason": "return"}]}]}

FORMS = {"dm26ex2-pr009": FORM_NYAHAN,
         "dm26rp1-sp001": FORM_BAAL}
PROTO_OF = {"dm26ex2-pr009": "T1348",
            "dm26rp1-sp001": "T1349"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _drive(e, play=None, stop=None, limit=1200):
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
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
            return
    raise AssertionError("limit reached")


# ---------- parse / validation ----------

def test_pilot494_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities", "free_if"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        if "free_if" in form:
            assert d.free_if == form["free_if"]


def test_pilot494_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        if "free_if" in form:
            assert d.free_if == form["free_if"]


def test_pilot494_invalid_forms():
    bad = copy.deepcopy(FORM_NYAHAN)
    bad["abilities"][0]["effect"][0]["body"][0]["select"][
        "zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_BAAL)
    bad["abilities"][1]["effect"][0]["select"]["filter"][
        "any_of"][0]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot494_nyahan_puts_facedown_mana(rules):
    """ニャハン型: 出た時、手札1枚を裏向きに
    マナゾーンに置ける（マナが1枚増え、
    そのカードは裏向き）。"""
    e = _build(rules,
               {"hand": ["T1348", "T001"], "mana": ["T005"] * 2,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    before = len(e.zlist("mana", 0))
    _drive(e, play="T1348",
           stop=lambda e: len(e.zlist("mana", 0)) > before)
    mana = e.zlist("mana", 0)
    assert len(mana) == before + 1
    fd = [c for c in mana if e.s.cards[c].face_down]
    assert len(fd) == 1


def test_pilot494_nyahan_leave_returns_oracle(rules):
    """ニャハン型: 破壊されて離れた時、
    マナゾーンのオラクル・カード（同型）を
    手札に戻せる。対象外の T001 は残る。"""
    e = _build(rules,
               {"bz": ["T1348"], "mana": ["T1348", "T001"],
                "deck": ["T001"] * 10},
               {"hand": ["T006"], "mana": ["T005"] * 3,
                "deck": ["T001"] * 15})
    _drive(e, play="T006",
           stop=lambda e: any(
               e.s.cards[c].defn == "T1348"
               for c in e.zlist("hand", 0)))
    assert any(e.s.cards[c].defn == "T1348"
               for c in e.zlist("hand", 0))
    mana_defns = [e.s.cards[c].defn for c in e.zlist("mana", 0)]
    assert mana_defns == ["T001"]


def test_pilot494_baal_free_if_five_facedown(rules):
    """バアル型: 裏向きマナが5枚あれば
    play:…:free が出て、マナをタップせずに
    召喚できる。4枚では出ない。"""
    e = _build(rules,
               {"hand": ["T1349"], "mana": ["T005"] * 5,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    for c in e.zlist("mana", 0):
        e.s.cards[c].face_down = True
    seen = {}

    def stop(e):
        return "keys" in seen

    # main 決定まで進めて選択肢を記録する
    for _ in range(200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            seen["keys"] = keys
            assert "play:T1349:free" in keys
            e.answer([keys.index("play:T1349:free")])
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "keys" in seen
    _drive(e, stop=lambda e: any(
        e.s.cards[c].defn == "T1349" for c in e.zlist("bz", 0)))
    assert all(not e.s.cards[c].tapped
               for c in e.zlist("mana", 0))

    e = _build(rules,
               {"hand": ["T1349"], "mana": ["T005"] * 5,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    mana = e.zlist("mana", 0)
    for c in mana[:4]:
        e.s.cards[c].face_down = True
    for _ in range(200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            assert "play:T1349:free" not in keys
            assert "play:T1349" not in keys  # マナ5枚では払えない
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    else:
        raise AssertionError("main not reached")


def test_pilot494_baal_cip_returns_zenith(rules):
    """バアル型: 出た時、墓地のゼニス・
    カードを手札に戻す。対象外のカードは
    墓地に残る。あわせて、出たターンでも
    attack_player が許可される。"""
    e = _build(rules,
               {"hand": ["T1349"], "mana": ["T005"] * 10,
                "graveyard": ["T1349", "T001"],
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1349",
           stop=lambda e: any(
               e.s.cards[c].defn == "T1349"
               for c in e.zlist("bz", 0))
           and any(e.s.cards[c].defn == "T1349"
                   for c in e.zlist("hand", 0)))
    gy = [e.s.cards[c].defn for c in e.zlist("graveyard", 0)]
    assert gy == ["T001"]
    mine = e.bz_tops(0)[0]
    assert e.permits(mine, "attack_player")
