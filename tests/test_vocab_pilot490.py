"""語彙パイロット第490弾: exile_filter
（エグザイルではないクリーチャーを
選ぶ、pure 1件）— ドリフト（filter の
not_types: [exile_creature]）。

gap 名 exile_filter と partial の注記は
古い記録で、「エグザイルではない
クリーチャー」は filter の not_types:
[exile_creature]（第266弾の型印）で
そのまま受けられる。相手に自身の
クリーチャーを選ばせるのは chooser:
opp の確立形。

対象は pure 1件:
- dmd13-003 裂竜の鉄槌 ヨルムンガルド
  （proto T1341 型、alias 無し）
対象 id は real.yaml / real_akashic.yaml
/ real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれ
にも未登録（選定段階で実測）。

センサス（rejects 1,794件）: pure 1,648件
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

NON_EXILE = {"types": ["creature"],
             "not_types": ["exile_creature"]}

FORM_YORU = {
    "id": "dmd13-003", "name": "裂竜の鉄槌 ヨルムンガルド",
    "types": ["creature"],
    "civs": ["nature"],
    "cost": 8, "power": 6000,
    "races": ["アウトレイジMAX"],
    "mana": 1,
    "text": ("このクリーチャーをバトルゾーンに出した時、"
             "バトルゾーンにある自分の、エグザイルではない"
             "クリーチャーを２体選び、マナゾーンに置く。"
             "その後、相手はバトルゾーンにある自身の、"
             "エグザイルではないクリーチャーを２体選び、"
             "マナゾーンに置く。W・ブレイカー（この"
             "クリーチャーはシールドを２枚ブレイクする）"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "you",
                         "filter": NON_EXILE, "count": 2},
              "to": "mana", "reason": "charge"},
             {"op": "move",
              "select": {"zone": "bz", "owner": "opp",
                         "chooser": "opp",
                         "filter": NON_EXILE, "count": 2},
              "to": "mana", "reason": "charge"}]}]}

FORMS = {"dmd13-003": FORM_YORU}
PROTO_OF = {"dmd13-003": "T1341"}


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

def test_pilot490_proto_parse(rules):
    form = FORM_YORU
    c = proto_card("T1341")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "keywords",
              "abilities"):
        assert c[k] == form[k], k
    d = rules.cards["T1341"]
    assert d.abilities[-len(form["abilities"]):] == \
        form["abilities"]


def test_pilot490_forms_raw_parse():
    d = parse_card(copy.deepcopy(FORM_YORU), TABLES)
    assert d.abilities[-len(FORM_YORU["abilities"]):] == \
        FORM_YORU["abilities"]


def test_pilot490_invalid_forms():
    bad = copy.deepcopy(FORM_YORU)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_YORU)
    bad["abilities"][0]["effect"][1]["select"]["filter"][
        "bogus_key"] = 1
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


def test_pilot490_yoru_moves_non_exile_to_mana(rules):
    """ヨルムンガルド型: 出た時、自分の
    非エグザイル２体と、相手の非エグザイル
    ２体がマナゾーンに置かれる。エグザイル
    T1340 は両陣営とも場に残る。"""
    e = _build(rules,
               {"hand": ["T1341"],
                "bz": ["T001", "T005", "T1340"],
                "mana": ["T001"] * 8},
               {"bz": ["T001", "T008", "T1340"],
                "mana": ["T001"] * 2,
                "deck": ["T001"] * 15})
    mana0 = len(e.zlist("mana", 0))
    mana1 = len(e.zlist("mana", 1))
    _drive(e, play="T1341",
           stop=lambda e: len(e.zlist("mana", 0)) >= mana0 + 2
           and len(e.zlist("mana", 1)) >= mana1 + 2)
    assert len(e.zlist("mana", 0)) == mana0 + 2
    assert len(e.zlist("mana", 1)) == mana1 + 2
    assert "T1340" in _defns(e, "bz", 0)   # エグザイルは対象外
    assert "T1340" in _defns(e, "bz", 1)
    assert "T1341" in _defns(e, "bz", 0)
