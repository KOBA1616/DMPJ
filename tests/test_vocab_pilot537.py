"""語彙パイロット第537弾: civilization_protection
（文明の一致で決まる攻撃・ブロックの保護、pure 2件）。

不足は「攻撃側の文明を、場のカード群から動的に求める」
形が無かったこと:

- dm25-031 ブルファリオン型: 「このクリーチャーと同じ
  文明」は第538弾グラリスの確立形（deny be_attacked の
  other {civs: {civs_of: self}}）で足り、be_blocked も
  同じ other で対称に書ける（追加語彙なし）。
- dm25-041 カメレオス型: 「バトルゾーンにある自分の
  クリーチャーと同じ文明」は civs_of の参照先が単一の
  参照（self / 変数）しか無く、ゾーン内のカード群の
  文明の和集合が取れなかった。本弾で式 civs_of に
  セレクタ形を追加する（defs.py の検証でセレクタとして
  照合／ selectors.py の評価で candidates の文明の
  和集合／ schema.py の civs_of を anyOf に拡張し
  card.schema.json を再生成。3点セット）。

proto:
- T1428（ブルファリオン型、dm25-031）
- T1429（カメレオス型、dm25-041）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

_ZONE_CIVS = {"civs_of": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}}}

FORM_1428 = {
    "id": "T1428", "name": "ブルファリオン型",
    "types": ["creature"], "civs": ["light", "water", "nature"],
    "cost": 6, "power": 6000,
    "races": ["アーク・セラフィム", "グレートメカオー", "グランド・デビル"],
    "mana": 1, "tap_entry": True,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_attacked",
              "other": {"civs": {"civs_of": "self"}}},
             {"action": "be_blocked",
              "other": {"civs": {"civs_of": "self"}}}]}}],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーは、このクリーチャーと同じ文明を持つ"
             "クリーチャーに攻撃またはブロックされない。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)"),
}

FORM_1429 = {
    "id": "T1429", "name": "カメレオス型",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 1000,
    "races": ["グランド・デビル"],
    "mana": 1,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_attacked",
              "other": {"civs": copy.deepcopy(_ZONE_CIVS)}},
             {"action": "be_blocked",
              "other": {"civs": copy.deepcopy(_ZONE_CIVS)}}]}}],
    "text": ("このクリーチャーは、バトルゾーンにある自分の"
             "クリーチャーと同じ文明を持つクリーチャーから、"
             "攻撃またはブロックされない。"),
}


def test_parse_and_skeleton_1428():
    d = find(PROTO, "T1428")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1428


def test_parse_and_skeleton_1429():
    d = find(PROTO, "T1429")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1429


def test_pilot537_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1428, FORM_1429):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot537_invalid_forms():
    # セレクタ形の未知ゾーン
    bad = copy.deepcopy(FORM_1429)
    bad["abilities"][0]["mod"]["deny"][0]["other"]["civs"][
        "civs_of"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # セレクタ形の未知キー
    bad = copy.deepcopy(FORM_1429)
    bad["abilities"][0]["mod"]["deny"][0]["other"]["civs"][
        "civs_of"] = {"bogus": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # 参照形は従来どおり受理される（回帰）
    ok = copy.deepcopy(FORM_1429)
    ok["abilities"][0]["mod"]["deny"][0]["other"]["civs"] = \
        {"civs_of": "self"}
    parse_card(ok, TABLES)


# ---------- 実挙動 ----------

def _cid(e, player, defn):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def test_bulfarion_self_civs_protection(rules):
    """ブルファリオン型（光/水/自然）: 同じ文明を持つ
    クリーチャーに攻撃されず、ブロックもされない。
    火（共通文明なし）はどちらもできる。"""
    e = setup(rules,
              {"bz": ["T1428"]},
              {"bz": ["T004", "T005", "T001"]})
    target = _cid(e, 0, "T1428")
    light_atk = _cid(e, 1, "T004")     # 光
    fire_atk = _cid(e, 1, "T005")      # 火
    nature_atk = _cid(e, 1, "T001")    # 自然
    assert e.permits(target, "be_attacked", light_atk) is False
    assert e.permits(target, "be_attacked", nature_atk) is False
    assert e.permits(target, "be_attacked", fire_atk) is True
    # ブロック側: 攻撃するブルファリオン型は光では
    # ブロックされず、火ではブロックされる
    assert e.permits(target, "be_blocked", light_atk) is False
    assert e.permits(target, "be_blocked", fire_atk) is True


def test_kameleos_zone_civs_protection(rules):
    """カメレオス型（水）＋味方の火クリーチャー:
    和集合は {水, 火}。火・水の攻撃側からは攻撃されず、
    自然からは攻撃される。ブロックも同じ。"""
    e = setup(rules,
              {"bz": ["T1429", "T005"]},
              {"bz": ["T005", "T009", "T001"]})
    target = _cid(e, 0, "T1429")
    fire_atk = _cid(e, 1, "T005")      # 火（味方と一致）
    water_atk = _cid(e, 1, "T009")     # 水（自身と一致）
    nature_atk = _cid(e, 1, "T001")    # 自然（一致なし）
    assert e.permits(target, "be_attacked", fire_atk) is False
    assert e.permits(target, "be_attacked", water_atk) is False
    assert e.permits(target, "be_attacked", nature_atk) is True
    assert e.permits(target, "be_blocked", fire_atk) is False
    assert e.permits(target, "be_blocked", nature_atk) is True


def test_kameleos_without_ally_only_own_civ(rules):
    """対照: 味方がいなければ和集合は自身の水だけ。
    火の攻撃側は攻撃できる。"""
    e = setup(rules,
              {"bz": ["T1429"]},
              {"bz": ["T005", "T009"]})
    target = _cid(e, 0, "T1429")
    fire_atk = _cid(e, 1, "T005")
    water_atk = _cid(e, 1, "T009")
    assert e.permits(target, "be_attacked", fire_atk) is True
    assert e.permits(target, "be_attacked", water_atk) is False
