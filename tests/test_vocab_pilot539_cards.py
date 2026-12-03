"""語彙パイロット第539弾の実カード parse テスト（ラウンド573で登録）。

no_untap_next_without_tap 家族2件:
- dm23bd5-013 龍装の調べ 初不 / ホーリー・スパーク（ツインパクト。
  クリーチャー面: ブロッカー＋W・ブレイカー＋誘発2つ
  （出た時／自分が名前に《スパーク》とある呪文を唱えた時）に
  freeze で相手クリーチャーすべてへ印。呪文面: S・トリガー＋全体タップ）
- dm23rp4x-040 ルベル・ゴル・ゲルス（革命チェンジ＋W・ブレイカー＋
  出た時に freeze で相手のエレメント1つとマナ1枚へ印）
"""
import copy
from pathlib import Path

from tests._conv_cache import find  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_FREEZE_ALL_OPP_CREATURES = {
    "op": "freeze",
    "select": {"zone": "bz", "owner": "opp",
               "filter": {"types": ["creature"]}, "count": "all"}}

FORM_SHOHATSU = {
    "id": "dm23bd5-013", "name": "龍装の調べ 初不 / ホーリー・スパーク",
    "mana": 1,
    "text": ("ブロッカー / W・ブレイカー / "
             "このクリーチャーが出た時または自分が名前に"
             "《スパーク》とある呪文を唱えた時、相手の"
             "クリーチャーは次の相手のターンのはじめに"
             "アンタップしない。 ／ S・トリガー / "
             "相手のクリーチャーをすべてタップする。"),
    "faces": [
        {"name": "龍装の調べ 初不",
         "types": ["creature"], "civs": ["light"],
         "cost": 6, "power": 7500,
         "races": ["ドラゴンギルド", "メタリカ"],
         "keywords": ["blocker", "double_breaker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": [copy.deepcopy(_FREEZE_ALL_OPP_CREATURES)]},
             {"kind": "trigger",
              "when": {"event": "cast",
                       "subject": {"owner": "you",
                                   "filter": {"types": ["spell"],
                                              "name_has": "スパーク"}}},
              "effect": [copy.deepcopy(_FREEZE_ALL_OPP_CREATURES)]},
         ]},
        {"name": "ホーリー・スパーク",
         "types": ["spell"], "civs": ["light"], "cost": 6,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "tap",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": "all"}}]},
    ],
}

FORM_RUBEL = {
    "id": "dm23rp4x-040", "name": "ルベル・ゴル・ゲルス",
    "types": ["creature"], "civs": ["light", "darkness"],
    "cost": 7, "power": 9500,
    "races": ["メカ・エンジェル・コマンド"],
    "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"cost_ge": 5,
                                         "race_has": "メカ"}}},
         "effect": [
             {"op": "swap",
              "out": {"ref": "event.subject"},
              "in": {"ref": "self"}}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "freeze",
              "select": {"zone": "bz", "owner": "opp", "count": 1}},
             {"op": "freeze",
              "select": {"zone": "mana", "owner": "opp", "count": 1}},
         ]},
    ],
    "text": ("革命チェンジ：コスト５以上のメカ（自分のコスト５以上の"
             "メカが攻撃する時、そのクリーチャーと手札にあるこの"
             "クリーチャーを入れ替えてもよい）\n"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
             "このクリーチャーが出た時、相手のエレメント１つと、相手の"
             "マナゾーンにあるカードを１枚選ぶ。次の相手のターンのはじめに、"
             "それらのカードはアンタップしない。"),
}


def test_shohatsu_registered_form():
    d = find(CONV, "dm23bd5-013")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_SHOHATSU
    assert d["source"]["aliases"] == ["dmbd14-008", "dmrp06-s02"]


def test_rubel_registered_form():
    d = find(CONV, "dm23rp4x-040")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_RUBEL
    assert d["source"]["aliases"] == ["dm23rp4-040"]
