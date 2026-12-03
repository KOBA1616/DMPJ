"""語彙パイロット第538弾の実カード parse テスト（第572弾で登録）。

only_from_hand_play_restriction 家族2件:
- dm23ex1-008 反逆龍 5000typeR / 無法頂上会談（ツインパクト。
  クリーチャー面: 墓地数による自己軽減＋CIP 全体破壊＋
  「手札からしかクリーチャーを出せない」制限 static 10個。
  呪文面: 3ドロー2ディスカード）
- dm25ex2-022 真聖霊王アルカヴァイン（G-NEO＋光コスト−1＋
  「手札以外からエレメントを出せない」制限 static 10個）
"""
import copy
from pathlib import Path

from tests._conv_cache import find

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_ZONES = ["deck", "graveyard", "mana", "shield", "hyper"]


def _restrictions(filter_=None):
    out = []
    for owner in ("you", "opp"):
        for z in _ZONES:
            aff = {"zone": z, "owner": owner}
            if filter_:
                aff["filter"] = copy.deepcopy(filter_)
            out.append({"kind": "static", "affects": aff,
                        "mod": {"deny": ["enter_bz"]}})
    return out


FORM_5000TYPER = {
    "id": "dm23ex1-008", "name": "反逆龍 5000typeR / 無法頂上会談",
    "mana": 1,
    "text": ("このクリーチャーの召喚コストを、自分の墓地にある"
             "クリーチャー１体につき１少なくする。ただし、コストは"
             "０以下にはならない。 / "
             "このクリーチャーが出た時、パワー5000以下の"
             "クリーチャーをすべて破壊する。 / "
             "すべてのプレイヤーは、手札からしかクリーチャーを"
             "出せない。 / スピードアタッカー / T・ブレイカー ／ "
             "カードを３枚引き、自分の手札を２枚捨てる。"),
    "faces": [
        {"name": "反逆龍 5000typeR",
         "types": ["creature"], "civs": ["fire"],
         "cost": 12, "power": 12000,
         "races": ["アウトレイジMAX"],
         "keywords": ["speed_attacker", "triple_breaker"],
         "abilities": [
             {"kind": "static", "zone": "hand", "affects": "self",
              "mod": {"cost": {"amount": -1,
                               "count": {"zone": "graveyard",
                                         "owner": "you",
                                         "filter": {
                                             "types": ["creature"]}}}}},
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "any",
                              "filter": {"types": ["creature"],
                                         "power_le": 5000},
                              "count": "all"}}]},
             *_restrictions({"types": ["creature"]}),
         ]},
        {"name": "無法頂上会談",
         "types": ["spell"], "civs": ["water"], "cost": 3,
         "spell": [
             {"op": "draw", "count": 3},
             {"op": "discard",
              "select": {"zone": "hand", "owner": "you", "count": 2}}]},
    ],
}

FORM_ARCAVINE = {
    "id": "dm25ex2-022", "name": "真聖霊王アルカヴァイン",
    "types": ["creature"], "civs": ["light"],
    "cost": 5, "power": 9500,
    "races": ["エンジェル・コマンド"],
    "mana": 1, "neo": True,
    "evolve_from": {"civs": ["light"]},
    "keywords": ["double_breaker", "g_neo"],
    "text": ("G-NEO進化：光のクリーチャー１体の上に置いてもよい。"
             "（カードが下にあれば、NEO進化クリーチャーとして扱い、"
             "離れる時、かわりに下のカードすべてが離れる）\n"
             "W・ブレイカー\n"
             "プレイヤーは手札以外からエレメントを出せない。\n"
             "自分の光のクリーチャーの召喚コストを１少なくする。"
             "ただし、コストは０以下にはならない。"),
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"civs": ["light"],
                                "types": ["creature"]}},
         "mod": {"cost": -1}},
        *_restrictions(),
    ],
}


def test_5000typer_registered_form():
    d = find(CONV, "dm23ex1-008")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_5000TYPER


def test_arcavine_registered_form():
    d = find(CONV, "dm25ex2-022")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_ARCAVINE
