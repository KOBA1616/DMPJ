"""語彙パイロット第543弾: self_break_own_shield
（効果で相手と自分のシールドをブレイクする）。

rejects の gap `self_break_own_shield` は純粋1件
（dmrp06-007 龍装車 マグマジゴク/地獄スクラッパー）。不足とされた
「自分のシールドをブレイクする」は既存の op break {player: you} で
表せる（登録済みの自分のシールドブレイクと同じ形。ブレイクの帰属は
エンジンが効果の発生源クリーチャーに自動で付ける）。相手分は
{player: opp}。残りの条項もすべて確立形:
- 出た時誘発は when {event: move, to: bz, subject: self}
- 「自分が名前に《スクラッパー》とある呪文を唱えた時」は
  when {event: cast, subject: {owner: you, filter: {types: [spell],
  name_has: スクラッパー}}}
- 呪文面「パワーの合計が5000以下になるように好きな数選び、破壊する」は
  select の total_power_le（dmd20-017 スーパー炎獄スクラッパーと同型）
新語彙・エンジン変更なしのドリフト解消であることを固定する。

proto T1437 = 龍装車マグマジゴク型（クリーチャー面）
proto T1438 = 地獄スクラッパー型（呪文面）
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
SCHEMA = json.loads((ROOT / "data" / "schema" / "card.schema.json")
                    .read_text(encoding="utf-8"))

_BREAKS = [{"op": "break", "player": "opp", "count": 1},
           {"op": "break", "player": "you", "count": 1}]

FORM_MAGMA = {
    "id": "T1437", "name": "龍装車マグマジゴク型",
    "types": ["creature"], "civs": ["fire"], "cost": 7, "power": 6000,
    "races": ["ドラゴンギルド", "ビートジョッキー"], "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": _BREAKS},
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"],
                                         "name_has": "スクラッパー"}}},
         "effect": _BREAKS},
    ],
    "text": ("スピードアタッカー\nW・ブレイカー\n"
             "このクリーチャーがバトルゾーンに出た時あるいは自分が"
             "名前に《スクラッパー》とある呪文を唱えた時、この"
             "クリーチャーは相手のシールドを１つブレイクする。"
             "その後、自分のシールドを１つブレイクする。"),
}

FORM_JIGOKU = {
    "id": "T1438", "name": "地獄スクラッパー型",
    "types": ["spell"], "civs": ["fire"], "cost": 7, "mana": 1,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]},
                    "total_power_le": 5000}},
    ],
    "text": ("S・トリガー\n相手のクリーチャーを、パワーの合計が"
             "5000以下になるように好きな数選び、破壊する。"),
}


def test_skeleton_creature():
    d = find(PROTO, "T1437")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_MAGMA


def test_skeleton_spell():
    d = find(PROTO, "T1438")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_JIGOKU


def test_parse():
    parse_card(find(PROTO, "T1437"), TABLES)
    parse_card(find(PROTO, "T1438"), TABLES)


def test_schema():
    import jsonschema
    jsonschema.validate(find(PROTO, "T1437"), SCHEMA)
    jsonschema.validate(find(PROTO, "T1438"), SCHEMA)


def test_invalid_forms():
    # break の player に不正な値
    bad = copy.deepcopy(FORM_MAGMA)
    bad["abilities"][0]["effect"][0]["player"] = "both"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # total_power_le は式（数値）でなければならない
    bad = copy.deepcopy(FORM_JIGOKU)
    bad["spell"][0]["select"]["total_power_le"] = "五千"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, hook, limit=900):
    """hook(e, d, keys) は答えのリスト / None（既定） / "stop" を返す。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        ans = hook(e, d, keys)
        if ans == "stop":
            return
        if ans is not None:
            e.answer(ans)
            continue
        kind = d["kind"]
        if kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def _owners(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player)
                  if zone != "bz" or e.s.cards[c].controller == player)


def test_cip_breaks_both_players_shields(rules):
    """出た時: 相手のシールドを1つブレイクし、その後、自分の
    シールドを1つブレイクする（どちらも持ち主の手札に加わる）。"""
    e = setup(rules,
              {"hand": ["T1437"],
               "mana": ["T005", "T001", "T001", "T001",
                        "T001", "T001", "T001"]},
              {"bz": ["T001"]})
    st = {}

    def hook(e, d, keys):
        if st.get("played") and len(e.zlist("shield", 0)) == 4 \
                and len(e.zlist("shield", 1)) == 4:
            return "stop"
        if d["kind"] == "main" and not st.get("played"):
            if "play:T1437" in keys:
                st["played"] = True
                return [keys.index("play:T1437")]
            return None
        if d["kind"] == "choose_cards":
            return [0]
        return None

    _drive(e, hook)
    assert st.get("played")
    assert len(e.zlist("shield", 1)) == 4
    assert len(e.zlist("shield", 0)) == 4
    # ブレイクされたシールド（フィラー）はそれぞれの手札へ
    assert "T001" in _owners(e, "hand", 1)
    assert _owners(e, "hand", 0) == ["T001"]


def test_spell_face_destroys_within_total_power(rules):
    """呪文面: パワーの合計が5000以下になるように好きな数を破壊
    （T001=2000 と T008=1000 を選び、T005=3000 は残す）。"""
    e = setup(rules,
              {"hand": ["T1438"],
               "mana": ["T005", "T001", "T001", "T001",
                        "T001", "T001", "T001"]},
              {"bz": ["T001", "T008", "T005"]})
    st = {}

    def hook(e, d, keys):
        if "T008" in _owners(e, "graveyard", 1):
            return "stop"
        if d["kind"] == "main" and not st.get("cast"):
            if "play:T1438" in keys:
                st["cast"] = True
                return [keys.index("play:T1438")]
            return None
        if d["kind"] == "choose_cards":
            # 合計パワー制約つき選択は1枚ずつ反復して諮問される
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn in ("T001", "T008")),
                       None)
            if hit is not None:
                return [hit]
            return []   # 対象が尽きたら選択を終える（好きな数）
        return None

    _drive(e, hook)
    assert st.get("cast")
    assert "T001" in _owners(e, "graveyard", 1)
    assert "T008" in _owners(e, "graveyard", 1)
    assert _owners(e, "bz", 1) == ["T005"]
