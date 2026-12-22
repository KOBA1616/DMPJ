# -*- coding: utf-8 -*-
"""第891弾の実カード側: dm25ex2-004「水神 ミヅハノメノカミ」。

次のラウンドは FORM_891 をそのまま提出する（alias dm25ex2-chog03 は
自動付与の見込み。補完は text＋keywords のみで、partial の abilities は
完成済みのため追加の補完は要らない）。ラウンド809で登録済み。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

TEXT_891 = ("ブロッカー\nW・ブレイカー\nこのクリーチャーは、呪文によって相手に選ばれない。\n"
            "このクリーチャーが出た時または自分のターンのはじめに、相手は自身の山札の上から"
            "クリーチャーが出るまで表向きにし、そのクリーチャーを墓地に置き、山札をシャッフルする。"
            "自分はこうして墓地に置いたクリーチャーの「このクリーチャーが出た時」で始まる能力を"
            "すべて使ってもよい。\n相手のクリーチャーが攻撃するなら、その攻撃先は自分が選ぶ。")

# partial（ラウンド295）の abilities に attack_target_choice の常在型を足すだけ。
# partial 本体は rejects.jsonl の行から取ったものと同一。
_PARTIAL_ABILITIES = [
    {"kind": "static", "affects": "self",
     "mod": {"deny": [{"action": "be_chosen",
                       "other": {"types": ["spell"]}}]}},
    {"kind": "trigger", "when": {"event": "move", "to": "bz", "subject": "self"},
     "effect": [
         {"op": "reveal_until", "player": "opp",
          "filter": {"types": ["creature"]}, "as": "found"},
         {"op": "if", "cond": {"exists": {"ref": "found"}},
          "then": [{"op": "move", "select": {"ref": "found"},
                    "to": "graveyard", "reason": "put"}]},
         {"op": "shuffle", "player": "opp"},
         {"op": "if", "cond": {"exists": {"ref": "found"}},
          "then": [{"op": "may", "body": [
              {"op": "use_entry_abilities", "select": {"ref": "found"}}]}]},
     ]},
    {"kind": "trigger", "when": {"event": "turn_start", "player": "you"},
     "effect": [
         {"op": "reveal_until", "player": "opp",
          "filter": {"types": ["creature"]}, "as": "found"},
         {"op": "if", "cond": {"exists": {"ref": "found"}},
          "then": [{"op": "move", "select": {"ref": "found"},
                    "to": "graveyard", "reason": "put"}]},
         {"op": "shuffle", "player": "opp"},
         {"op": "if", "cond": {"exists": {"ref": "found"}},
          "then": [{"op": "may", "body": [
              {"op": "use_entry_abilities", "select": {"ref": "found"}}]}]},
     ]},
]

FORM_891 = {
    "id": "dm25ex2-004", "name": "水神 ミヅハノメノカミ",
    "types": ["creature"], "civs": ["water"],
    "cost": 5, "power": 8000,
    "races": ["ミズガミ", "ロスト・クルセイダー", "ドラゴン"],
    "mana": 1, "keywords": ["blocker", "double_breaker"],
    "abilities": _PARTIAL_ABILITIES + [
        {"kind": "static", "affects": "self",
         "mod": {"attack_target_choice": True}},
    ],
    "text": TEXT_891,
    "source": {"official": "dm25ex2-004", "review": "pending"},
}


def test_pilot891_cards_parse():
    assert parse_card(copy.deepcopy(FORM_891), TABLES) is not None


def test_pilot891_cards_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_891)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot891_cards_static_matches_proto():
    """提出形の attack_target_choice 常在型は T1900 のものと同一。"""
    assert FORM_891["abilities"][-1] == find(PROTO, "T1900")["abilities"][0]
    assert FORM_891["abilities"][:-1] == _PARTIAL_ABILITIES


def test_pilot891_cards_registered():
    """登録後: dm25ex2-004 は converted にあり、rejects に無い（ラウンド809）。
    alias dm25ex2-chog03 が source に自動付与される。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = [c for c in conv["cards"] if c["id"] == "dm25ex2-004"]
    assert len(reg) == 1
    assert reg[0]["abilities"] == FORM_891["abilities"]
    assert reg[0].get("keywords") == ["blocker", "double_breaker"]
    assert reg[0]["source"].get("aliases") == ["dm25ex2-chog03"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm25ex2-004" for r in rows)
    assert not any(r["id"] == "dm25ex2-chog03" for r in rows)
