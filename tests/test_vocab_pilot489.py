"""語彙パイロット第489弾:
exile_category_restriction（自分の他の
《X》名エグザイルを出すことはできない、
pure 2件全件）— ドリフト（第266弾・
第481弾の制限の常在型5件）。

gap 名 exile_category_restriction と
partial の注記は古い記録で、制限そのもの
は第266弾で移行済みの確立形だった:
「自分の他の、名前に《X》とある
エグザイル・クリーチャーを出すことは
できない」は常在型5件（hand / graveyard
/ mana / deck / shield、filter
{name_has: X, types: [exile_creature]}、
mod {deny: [enter_bz]}、チーム・
エグザイルの無視は if の否定）。
残りの条項もすべて確立形（出た時の
全体破壊は destroy の選択形、山札上を
タップしてマナは move {to: mana,
tapped: true}、他の自分のクリーチャー
への power 修整は affects の other）。

対象は pure 2件全件:
- dm22ex2-036 制服槍 ブータン
  （proto T1338 型、alias dm22ex2-12a /
  dm22ex2-12b は独立行なし）
- dmr11-s03 翔帆轟音 グローバ・ライズ
  （proto T1339 型、alias 無し）
対象 id は real.yaml / real_akashic.yaml
/ real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれ
にも未登録（選定段階で実測）。

センサス（rejects 1,796件）: pure 1,650件
/ multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()


def _restriction(name):
    return [{"kind": "static",
             "affects": {"zone": z, "owner": "you",
                         "filter": {"name_has": name,
                                    "types": ["exile_creature"]}},
             "if": {"not": {"exists": {
                 "zone": ["hand", "bz"], "owner": "you",
                 "filter": {"name_has": "チーム・エグザイル"}}}},
             "mod": {"deny": ["enter_bz"]}}
            for z in ("hand", "graveyard", "mana", "deck",
                      "shield")]


FORM_BUTAN = {
    "id": "dm22ex2-036", "name": "制服槍 ブータン",
    "types": ["creature", "exile_creature"],
    "civs": ["darkness"],
    "cost": 2, "power": 8000,
    "races": ["アウトレイジMAX"],
    "mana": 1,
    "text": ("W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\nこのクリーチャーが出た時、"
             "自分のクリーチャーを２体破壊する。その後、"
             "相手は自身のクリーチャーを１体選び、破壊する。\n"
             "自分の他の、名前に《制服》とあるエグザイル・"
             "クリーチャーを出すことはできない。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": 2},
              "to": "graveyard", "reason": "destroy"},
             {"op": "move",
              "select": {"zone": "bz", "owner": "opp",
                         "chooser": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1},
              "to": "graveyard", "reason": "destroy"}]}] + _restriction("制服")}

FORM_GLOBA = {
    "id": "dmr11-s03", "name": "翔帆轟音 グローバ・ライズ",
    "types": ["creature", "exile_creature", "evolution"],
    "civs": ["nature"],
    "cost": 7, "power": 15000,
    "races": ["アウトレイジMAX"],
    "mana": 1,
    "evolve_from": {"race_has": "アウトレイジ",
                    "types": ["creature"]},
    "text": ("進化-自分のアウトレイジ１体の上に置く。"
             "このクリーチャーをバトルゾーンに出した時、"
             "自分の山札の上から４枚をタップしてマナゾーンに"
             "置いてもよい。バトルゾーンにある自分の他の"
             "クリーチャーすべてのパワーは+3000される。"
             "T・ブレイカー（このクリーチャーはシールドを"
             "３枚ブレイクする）自分の他の、名前に"
             "《翔帆轟音》とあるエグザイル・クリーチャーを"
             "バトルゾーンに出すことはできない。"),
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "deck", "owner": "you",
                             "from_top": 4, "count": "all"},
                  "to": "mana", "reason": "charge",
                  "tapped": True}]}]},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"]},
                     "other": True},
         "mod": {"power": 3000}}] + _restriction("翔帆轟音")}

FORMS = {"dm22ex2-036": FORM_BUTAN,
         "dmr11-s03": FORM_GLOBA}
PROTO_OF = {"dm22ex2-036": "T1338",
            "dmr11-s03": "T1339"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


# ---------- parse / validation ----------

def test_pilot489_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities", "evolve_from"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot489_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot489_invalid_forms():
    bad = copy.deepcopy(FORM_BUTAN)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_GLOBA)
    bad["abilities"][2]["affects"]["filter"]["bogus_key"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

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
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot489_butan_cip_destroys(rules):
    """ブータン型: 出た時、自分のクリーチャー
    ２体を破壊し、その後、相手は自身の
    クリーチャー１体を破壊する。"""
    e = _build(rules,
               {"hand": ["T1338"], "bz": ["T001", "T005"],
                "mana": ["T008", "T001"]},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive(e, play="T1338",
           stop=lambda e: len(_defns(e, "graveyard", 0)) >= 2
           and len(_defns(e, "graveyard", 1)) >= 1)
    assert len(_defns(e, "graveyard", 0)) == 2
    assert len(_defns(e, "graveyard", 1)) == 1


def test_pilot489_butan_restriction_blocks(rules):
    """ブータン型の制限: 場にいる間、《制服》名
    エグザイル T1340 は召喚できず、別名
    エグザイル T739 と非エグザイル T001 は
    出せる（第481弾の制限テストと同型）。"""
    e = _build(rules,
               {"bz": ["T1338"], "hand": ["T1340", "T739", "T001"],
                "mana": ["T005"] * 3 + ["T001"] * 8},
               {"deck": ["T001"] * 15})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1340" not in keys
    assert "play:T739" in keys
    assert "play:T001" in keys


def test_pilot489_globa_power_boost(rules):
    """グローバ型: 自分の他のクリーチャーは
    パワー+3000（T001 は 2000→5000）。
    自身は対象外（15000 のまま）。"""
    e = _build(rules,
               {"bz": ["T1339", "T001"], "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T001")
    assert e.chars_ro(cid).get("power") == 5000
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1339")
    assert e.chars_ro(cid).get("power") == 15000


def test_pilot489_globa_cip_mana_charge(rules):
    """グローバ型: 進化で出た時、山札の上から
    ４枚をタップしてマナゾーンに置く。"""
    e = _build(rules,
               {"hand": ["T1339"], "bz": ["T915"],
                "mana": ["T001"] * 7,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    mana0 = len(e.zlist("mana", 0))
    _drive(e, play="T1339",
           stop=lambda e: len(e.zlist("mana", 0)) >= mana0 + 4)
    assert len(e.zlist("mana", 0)) == mana0 + 4
    assert "T1339" in _defns(e, "bz", 0)
