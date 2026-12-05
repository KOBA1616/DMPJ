"""語彙パイロット第504弾:
attacker_restriction（攻撃できるクリーチャーを
種族・文明で制限する、pure 2件全件）— ドリフト
（deny be_attacked の other フィルタ:
not_race_has / {civs_of: self}）。

gap 名 attacker_restriction と partial の注記
「攻撃者を制限する語彙が無い」は古い記録で、
部品はすべて確立済みだった:

- ドロドロの「ドラゴンだけが、このクリーチャーを
  攻撃できる」は static {affects: self, mod:
  {deny: [{action: be_attacked, other:
  {not_race_has: ドラゴン}}]}}。deny の other は
  攻撃側に当てるフィルタで、not_race_has は
  第81弾の確立形（「ドラゴンではない」）。
- グラリスの「自分のクリーチャーは、同じ文明の
  クリーチャーから攻撃されない」は static
  {affects: {owner: you, filter: {types:
  [creature]}}, mod: {deny: [{action: be_attacked,
  other: {civs: {civs_of: self}}}]}}。other
  フィルタの式は対象側（攻撃されるクリーチャー）を
  基準に前評価される（第126弾）ため、civs_of: self
  は「そのクリーチャーと同じ文明」を返す
  （civs_of は第288弾）。

対象は pure 2件全件:
- dmx26-051 熱血龍 ドロドロ・ゲキカレーカラ・
  カレパン（火 / コスト5 / パワー5000 /
  ガイアール・コマンド・ドラゴン, カレーパン、
  proto T1367 型、alias dmr15-047 は
  独立した rejects 行なし）
- promoy3-002 電脳聖霊グラリス（光/水 /
  コスト4 / パワー4000 / エンジェル・コマンド,
  ゲル・フィッシュ、proto T1368 型、alias promoy3-036 は
  独立した rejects 行なし）
対象とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
実測。canon は両件とも自身と一致することも
確認済み）。

センサス（rejects 1,767件）: pure 1,621件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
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

FORM_DORODORO = {
    "id": "dmx26-051", "name": "熱血龍 ドロドロ・ゲキカレーカラ・カレパン",
    "types": ["creature"], "civs": ["fire"],
    "cost": 5, "power": 5000,
    "races": ["ガイアール・コマンド・ドラゴン", "カレーパン"],
    "mana": 1,
    "text": "ドラゴンだけが、このクリーチャーを攻撃できる。",
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"deny": [{"action": "be_attacked",
                           "other": {"not_race_has": "ドラゴン"}}]}}]}

FORM_GULARIS = {
    "id": "promoy3-002", "name": "電脳聖霊グラリス",
    "types": ["creature"], "civs": ["light", "water"],
    "cost": 4, "power": 4000,
    "races": ["エンジェル・コマンド", "ゲル・フィッシュ"],
    "mana": 1,
    "text": ("マナゾーンに置く時、このカードはタップして置く。"
             "自分のクリーチャーは、同じ文明のクリーチャーから攻撃されない。"),
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "filter": {"types": ["creature"]}},
         "mod": {"deny": [{"action": "be_attacked",
                           "other": {"civs": {"civs_of": "self"}}}]}}]}

FORMS = {"dmx26-051": FORM_DORODORO, "promoy3-002": FORM_GULARIS}
PROTO_OF = {"dmx26-051": "T1367", "promoy3-002": "T1368"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _cid(e, player, defn):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


# ---------- parse / validation ----------

def test_pilot504_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot504_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot504_invalid_forms():
    bad = copy.deepcopy(FORM_DORODORO)
    bad["abilities"][0]["mod"]["deny"][0]["other"] = {"bogus_key": True}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_GULARIS)
    bad["abilities"][0]["mod"]["deny"][0]["action"] = "be_attacked_by_moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot504_dorodoro_only_dragons_can_attack(rules):
    """ドロドロ型: ドラゴンでないクリーチャーは
    攻撃できず、ドラゴンは攻撃できる。"""
    e = _build(rules,
               {"bz": ["T1367"]},
               {"bz": ["T001", "T277"]})
    target = _cid(e, 0, "T1367")
    non_dragon = _cid(e, 1, "T001")   # 自然 / 種族テスト
    dragon = _cid(e, 1, "T277")       # 火 / アーマード・ドラゴン
    assert e.permits(target, "be_attacked", non_dragon) is False
    assert e.permits(target, "be_attacked", dragon) is True


def test_pilot504_gularis_same_civ_cannot_attack(rules):
    """グラリス型: 自分のクリーチャーは、それと
    同じ文明を持つクリーチャーから攻撃されない。
    対象は味方クリーチャー（光の T015）と
    グラリス自身（光/水）の両方で見る。"""
    e = _build(rules,
               {"bz": ["T1368", "T015"]},
               {"bz": ["T015", "T005", "T009"]})
    ally = _cid(e, 0, "T015")         # 光クリーチャー
    gularis = _cid(e, 0, "T1368")     # 光/水クリーチャー
    light_atk = _cid(e, 1, "T015")    # 光の攻撃側
    fire_atk = _cid(e, 1, "T005")     # 火の攻撃側
    water_atk = _cid(e, 1, "T009")    # 水の攻撃側
    # 光の味方は光からは攻撃されないが、火・水からは攻撃される
    assert e.permits(ally, "be_attacked", light_atk) is False
    assert e.permits(ally, "be_attacked", fire_atk) is True
    assert e.permits(ally, "be_attacked", water_atk) is True
    # グラリス自身（光/水）は光・水からは攻撃されず、火からは攻撃される
    assert e.permits(gularis, "be_attacked", light_atk) is False
    assert e.permits(gularis, "be_attacked", water_atk) is False
    assert e.permits(gularis, "be_attacked", fire_atk) is True
