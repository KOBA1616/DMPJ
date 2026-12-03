"""語彙パイロット第537弾の実カード parse テスト（第571弾で登録）。

civilization_protection 家族2件:
- dm25-031 霊王機ブルファリオン（tap_entry＋W・ブレイカー＋
  「このクリーチャーと同じ文明」保護。civs_of: self の確立形）
- dm25-041 封魔カメレオス（「自分のクリーチャーと同じ文明」
  保護。civs_of のセレクタ形＝第537弾の新基盤）
"""
from pathlib import Path

from tests._conv_cache import find

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_ZONE_CIVS = {"civs_of": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}}}

FORM_BULFARION = {
    "id": "dm25-031", "name": "霊王機ブルファリオン",
    "types": ["creature"], "civs": ["light", "water", "nature"],
    "cost": 6, "power": 6000,
    "races": ["アーク・セラフィム", "グレートメカオー", "グランド・デビル"],
    "mana": 1, "tap_entry": True,
    "keywords": ["double_breaker"],
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーは、このクリーチャーと同じ文明を持つ"
             "クリーチャーに攻撃またはブロックされない。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_attacked",
              "other": {"civs": {"civs_of": "self"}}},
             {"action": "be_blocked",
              "other": {"civs": {"civs_of": "self"}}}]}}],
}

FORM_KAMELEOS = {
    "id": "dm25-041", "name": "封魔カメレオス",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 1000,
    "races": ["グランド・デビル"],
    "mana": 1,
    "text": ("このクリーチャーは、バトルゾーンにある自分の"
             "クリーチャーと同じ文明を持つクリーチャーから、"
             "攻撃またはブロックされない。"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_attacked",
              "other": {"civs": dict(_ZONE_CIVS)}},
             {"action": "be_blocked",
              "other": {"civs": dict(_ZONE_CIVS)}}]}}],
}


def test_bulfarion_registered_form():
    d = find(CONV, "dm25-031")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_BULFARION


def test_kameleos_registered_form():
    d = find(CONV, "dm25-041")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_KAMELEOS
