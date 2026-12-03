"""語彙パイロット第540弾: same_name_bounce（選んだクリーチャーと同じ名前をすべて戻す）。

rejects の gap `same_name_bounce` は純粋1件
（dmrp04m-048 蓄積された魔力の渦）。不足は機構ではなく語彙名の
ドリフト: 「選んだクリーチャーと同じ名前を持つ他のクリーチャーを
すべて持ち主の手札に戻す」は、登録済みの連弾スパイラル
（dmr09-055）が持つ確立形
（bounce で1体選んで束縛し、filter {name: {name_of: {ref: <束縛>}}} で
同名すべてを bounce）でそのまま表せる。本弾は新語彙・エンジン
変更なしで、その形が dmrp04m-048 の文面（両プレイヤーの
クリーチャーが対象・それぞれ持ち主の手札に戻る）に効くことを
実挙動で固定する。

proto T1434 = 蓄積された魔力の渦型。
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

FORM_UZU = {
    "id": "T1434", "name": "蓄積された魔力の渦型",
    "types": ["spell"], "civs": ["water"], "cost": 4, "mana": 1,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"]},
                    "count": 1},
         "as": "first"},
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"],
                               "name": {"name_of": {"ref": "first"}}},
                    "count": "all"}},
    ],
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ唱えてもよい）\n"
             "クリーチャーを１体選ぶ。そのクリーチャーと、同じ名前を持つ"
             "他のクリーチャーをすべて、バトルゾーンから持ち主の手札に"
             "戻す。"),
}


def test_skeleton():
    d = find(PROTO, "T1434")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_UZU


def test_parse():
    parse_card(find(PROTO, "T1434"), TABLES)


def test_schema():
    import jsonschema
    jsonschema.validate(find(PROTO, "T1434"), SCHEMA)


def test_invalid_forms():
    # 未知のフィルタキー
    bad = copy.deepcopy(FORM_UZU)
    bad["spell"][1]["select"]["filter"]["namez"] = "x"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # 未知の op
    bad = copy.deepcopy(FORM_UZU)
    bad["spell"][0]["op"] = "moonwalk"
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


def test_same_name_all_bounced_to_owners_hands(rules):
    """渦を唱えて T001 を選ぶと、両軍の T001 がすべてそれぞれの
    持ち主の手札に戻り、異名のクリーチャーは残る。"""
    e = setup(rules,
              {"hand": ["T1434"],
               "mana": ["T009", "T001", "T004", "T005"],
               "bz": ["T001", "T005"]},
              {"bz": ["T001", "T008"]})
    st = {}

    def hook(e, d, keys):
        if d["kind"] == "main" and not st.get("played"):
            if "play:T1434" in keys:
                st["played"] = True
                return [keys.index("play:T1434")]
            return [keys.index("pass")] if "pass" in keys else None
        if d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == "T001"), None)
            if hit is not None:
                return [hit]
        if st.get("played") and d["kind"] == "attack" and d["player"] == 0:
            return "stop"
        return None

    _drive(e, hook)
    assert st.get("played")
    # バトルゾーン: 異名だけが残る（自軍 T005 / 相手 T008）
    assert _owners(e, "bz", 0) == ["T005"]
    assert _owners(e, "bz", 1) == ["T008"]
    # 手札: 同名 T001 がそれぞれの持ち主へ（相手の手札は T001 のみ。
    # 自軍は唱えた渦が墓地へ行くので T001 だけが増える）
    assert _owners(e, "hand", 1) == ["T001"]
    assert "T001" in _owners(e, "hand", 0)
    assert _owners(e, "graveyard", 0) == ["T1434"]
