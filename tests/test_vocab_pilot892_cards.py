# -*- coding: utf-8 -*-
"""第892弾の実カード側: dm25ex1-secchosp4「うららかもも＆ミノマル ー献身のヒロインー」。

次のラウンドは FORM_892 をそのまま提出する（alias dm25ex1-secsp4 /
dm25ex1-sp4 は自動付与の見込み。補完は text＋keywords のみで、partial の
abilities は完成済みのため追加の補完は要らない）。
dm25rp4-025「デル・フィンの虹勲章」は keep_selection_destroy_rest が残る
ため、このラウンドでは登録せず、execute 条項だけを partial に残して
keep_selection_destroy_rest へ差し戻す（T1903 のタップ条件つき置換が
その条項の形。タップ条件は「このエレメントがタップしていれば」）。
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

TEXT_892 = ("{GS} G・ストライク\n"
            "G・ゼロ：自分のパワー12000以上のクリーチャーが４体以上あれば、"
            "このクリーチャーをコストを支払わずに召喚してもよい。\n"
            "NEO進化：自然のクリーチャー１体の上に置いてもよい。\n"
            "マッハファイター　T・ブレイカー\n"
            "各ターンに一度、相手がクリーチャーではないカードを実行する時、"
            "かわりにそのカードを持ち主のマナゾーンに置いてもよい。"
            "（こうしてマナゾーンに置かれたカードは実行したことにならない）")

# partial（rejects.jsonl の行）の abilities に execute 置換を足すだけ。
_PARTIAL_ABILITIES = [
    {"kind": "trigger", "when": {"event": "move", "to": "bz", "subject": "self"},
     "effect": [
         {"op": "modify", "select": {"ref": "self"},
          "mod": {"allow": [{"action": "attack_creature",
                             "other": {"tapped": False}}]},
          "duration": "end_of_turn"},
     ]},
]

FORM_892 = {
    "id": "dm25ex1-secchosp4", "name": "うららかもも＆ミノマル ー献身のヒロインー",
    "types": ["creature"], "civs": ["nature"],
    "cost": 10, "power": 15000, "races": ["グランセクト"],
    "mana": 1, "neo": True,
    "evolve_from": {"civs": ["nature"]},
    "free_if": {"cmp": [{"count": {"filter": {"power_ge": 12000,
                                              "types": ["creature"]},
                                   "owner": "you", "zone": "bz"}},
                        ">=", 4]},
    "keywords": ["g_strike", "triple_breaker"],
    "abilities": _PARTIAL_ABILITIES + [
        {"kind": "replace", "optional": True, "once_per_turn": True,
         "when": {"event": "execute", "player": "opp",
                  "subject": {"filter": {"not_types": ["creature"]}}},
         "instead": [{"op": "move", "select": {"ref": "event.subject"},
                      "to": "mana", "reason": "put"}]},
    ],
    "text": TEXT_892,
    "source": {"official": "dm25ex1-secchosp4", "review": "pending"},
}

# dm25rp4-025 の execute 条項（タップ条件つき）。keep_selection_destroy_rest
# が残るため登録はしないが、条項の形は T1903 と同一であることを確認する。
FORM_892_TAMASEED_CLAUSE = {
    "kind": "replace", "optional": True, "once_per_turn": True,
    "if": {"tapped": True},
    "when": {"event": "execute", "player": "opp",
             "subject": {"filter": {"not_types": ["creature"]}}},
    "instead": [{"op": "move", "select": {"ref": "event.subject"},
                 "to": "mana", "reason": "put"}],
}


def test_pilot892_cards_parse():
    assert parse_card(copy.deepcopy(FORM_892), TABLES) is not None
    # タップ条件つき条項も、カードに載せた形で parse できる。
    mini = {"id": "T1903", "name": "試験・実行置換タマシード型",
            "types": ["tamaseed"], "civs": ["light"], "cost": 2,
            "races": ["テスト"], "text": "",
            "abilities": [copy.deepcopy(FORM_892_TAMASEED_CLAUSE)]}
    assert parse_card(mini, TABLES) is not None


def test_pilot892_cards_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_892)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot892_cards_replace_matches_proto():
    """提出形の execute 置換は T1902 のものと同一。
    dm25rp4-025 のタップ条件つき条項は T1903 のものと同一。"""
    assert FORM_892["abilities"][-1] == find(PROTO, "T1902")["abilities"][0]
    assert FORM_892["abilities"][:-1] == _PARTIAL_ABILITIES
    assert FORM_892_TAMASEED_CLAUSE == find(PROTO, "T1903")["abilities"][0]


def test_pilot892_cards_registered():
    """ラウンド810で dm25ex1-secchosp4 を登録済み。dm25rp4-025 は一度
    keep_selection_destroy_rest へ差し戻したが、2026-12-14 の形式内移植（5e5af29e）で登録された。
    どちらも converted にあり、rejects に無い。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dm25ex1-secchosp4" for c in conv["cards"])
    assert any(c["id"] == "dm25rp4-025" for c in conv["cards"])
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm25ex1-secchosp4" for r in rows)
    assert not any(r["id"] == "dm25rp4-025" for r in rows)
