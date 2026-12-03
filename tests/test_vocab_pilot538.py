"""語彙パイロット第538弾: only_from_hand_play_restriction
（「手札からしか出せない」の全体制限、pure 2件）。

不足とされた「手札以外から出せない」は、行き先ではなく
元のゾーンで絞る制限だが、登録済み dmrp19-s01（絶十）の
先例で、手札以外のゾーンを列挙した static
{affects: {zone: Z, owner: O}, mod: {deny: [enter_bz]}}
の組で表現できることが確立している。本弾はその適用範囲
の拡張（追加語彙なし）:

- dm23ex1-008 型: 「すべてのプレイヤーは、手札からしか
  クリーチャーを出せない」= owner you/opp の両方 ×
  5ゾーンに、クリーチャーだけを絞る filter を付ける。
- dm25ex2-022 型: 「プレイヤーは手札以外からエレメント
  を出せない」= owner you/opp の両方 × 5ゾーン、
  フィルタなし（全エレメント）。
- ゾーン列挙は deck / graveyard / mana / shield / hyper
  （絶十の列挙と同一）。affects の zone は単一文字列しか
  取れない（リストは検証で落ちることを実測）ため、
  ゾーンごとに static を分ける。

proto:
- T1430（5000typeR型、dm23ex1-008 のツインパクト写し）
- T1431（アルカヴァイン型、dm25ex2-022）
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


FORM_1430 = {
    "id": "T1430", "name": "反逆龍 5000typeR / 無法頂上会談",
    "mana": 1,
    "text": ("このクリーチャーの召喚コストを、自分の墓地にある"
             "クリーチャー１体につき１少なくする。ただし、コストは"
             "０以下にはならない。\n"
             "このクリーチャーが出た時、パワー5000以下の"
             "クリーチャーをすべて破壊する。\n"
             "すべてのプレイヤーは、手札からしかクリーチャーを"
             "出せない。\nスピードアタッカー\nT・ブレイカー\n"
             "／ カードを３枚引き、自分の手札を２枚捨てる。"),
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

FORM_1431 = {
    "id": "T1431", "name": "アルカヴァイン型",
    "types": ["creature"], "civs": ["light"],
    "cost": 5, "power": 9500,
    "races": ["エンジェル・コマンド"],
    "mana": 1, "neo": True,
    "evolve_from": {"civs": ["light"]},
    "keywords": ["double_breaker", "g_neo"],
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"civs": ["light"],
                                "types": ["creature"]}},
         "mod": {"cost": -1}},
        *_restrictions(),
    ],
    "text": ("G-NEO進化：光のクリーチャー１体の上に置いてもよい。"
             "（カードが下にあれば、NEO進化クリーチャーとして扱い、"
             "離れる時、かわりに下のカードすべてが離れる）\n"
             "W・ブレイカー\n"
             "プレイヤーは手札以外からエレメントを出せない。\n"
             "自分の光のクリーチャーの召喚コストを１少なくする。"
             "ただし、コストは０以下にはならない。"),
}


def test_parse_and_skeleton_1430():
    d = find(PROTO, "T1430")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1430


def test_parse_and_skeleton_1431():
    d = find(PROTO, "T1431")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1431


def test_pilot538_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1430, FORM_1431):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot538_invalid_forms():
    # affects の未知ゾーン
    bad = copy.deepcopy(FORM_1431)
    bad["abilities"][1]["affects"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # 未知の deny 行動
    bad = copy.deepcopy(FORM_1431)
    bad["abilities"][1]["mod"]["deny"] = ["enter_bz_please"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def test_arcavine_blocks_both_players_non_hand(rules):
    """アルカヴァイン型が場にいる間、両プレイヤーとも
    手札以外（墓地・マナ）からエレメントを出せない。
    手札からは出せる。"""
    e = setup(rules,
              {"bz": ["T1431"], "graveyard": ["T001"], "hand": ["T001"]},
              {"graveyard": ["T001"], "mana": ["T001"]})
    own_grave = _cid(e, "graveyard", 0, "T001")
    opp_grave = _cid(e, "graveyard", 1, "T001")
    opp_mana = _cid(e, "mana", 1, "T001")
    own_hand = _cid(e, "hand", 0, "T001")
    assert e.permits(own_grave, "enter_bz") is False
    assert e.permits(opp_grave, "enter_bz") is False
    assert e.permits(opp_mana, "enter_bz") is False
    assert e.permits(own_hand, "enter_bz") is True


def test_arcavine_control_without_source(rules):
    """対照: 発生源がいなければ墓地からでも出せる。"""
    e = setup(rules,
              {"graveyard": ["T001"]},
              {})
    grave = _cid(e, "graveyard", 0, "T001")
    assert e.permits(grave, "enter_bz") is True


def test_5000typer_blocks_creatures_only(rules):
    """5000typeR型: 制限はクリーチャーだけ。墓地の
    クリーチャーは両プレイヤーとも出せないが、
    墓地の呪文は enter_bz の制限を受けない
    （フィルタがクリーチャーに限る）。"""
    e = setup(rules,
              {"bz": ["T1430"], "graveyard": ["T001", "T003"]},
              {"graveyard": ["T001"]})
    own_grave_creature = _cid(e, "graveyard", 0, "T001")
    own_grave_spell = _cid(e, "graveyard", 0, "T003")
    opp_grave_creature = _cid(e, "graveyard", 1, "T001")
    assert e.permits(own_grave_creature, "enter_bz") is False
    assert e.permits(opp_grave_creature, "enter_bz") is False
    assert e.permits(own_grave_spell, "enter_bz") is True
