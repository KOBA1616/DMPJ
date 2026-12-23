# -*- coding: utf-8 -*-
"""第910弾の実カード側: dm26ex2-spr002「世界竜皇 ボルシャック・ヒカリスマ」。

次のラウンド828は FORM_910 をそのまま提出する（補完は text＋abilities のみ）。
partial は declare（手札）＋via 誘発＋攻撃時誘発まで銀行済み。alias の見込み:
dm26ex2-sprsec002／dm26ex2-sprsec002cho（partial の source.aliases 記載。main の
converted には無く、local の real／real_akashic／proto／converted にも独自行なし。
ラウンド側で提出前に照合すること）。stale 除去の見込み: なし。

条項:
- S革命チェンジ（第910弾のドリフト）: declare zone: hand（partial と同一）＋
  declare zone: shield（登録済み dm26ex2-014 と同形）。swap は via:
  revolution_change を刻み、via 誘発が走る。
- 「革命チェンジ」によって出た時または攻撃する時、山札の上から２枚を見る。その中から
  １枚を表向きでシールド化し、もう１枚を手札に加える（partial と同一）。
- 実行置換＋表向きシールド裏返し（第910弾のドリフト）: replace {when: {event:
  execute, player: opp, subject: {filter: {not_types: [creature]}}}, if:
  {exists: {zone: shield, owner: you, filter: {face_up: true}}}, optional: true,
  instead: [flip_face_down（表向きシールド1枚）, move event.subject → graveyard]}。
  第892弾の execute 置換形＋第871弾の flip_face_down op（登録済み dm26ex2-014 と同形）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, all_cards  # noqa: E402
from tests.test_vocab_pilot910 import TEXT_910  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"


def _declare(zone):
    return {"kind": "declare", "zone": zone,
            "when": {"event": "attack",
                     "subject": {"owner": "you",
                                 "filter": {"cost_ge": 5, "race_has": "アーマード"}}},
            "effect": [{"op": "swap", "out": {"ref": "event.subject"},
                        "in": {"ref": "self"}}]}


def _look():
    return [{"op": "choose",
             "select": {"zone": "deck", "owner": "you", "from_top": 2,
                        "look": True, "count": "all"},
             "as": "pile"},
            {"op": "choose", "select": {"ref": "pile", "count": 1}, "as": "picked"},
            {"op": "move", "select": {"ref": "picked"}, "to": "shield",
             "reason": "put", "face_up": True},
            {"op": "move", "select": {"ref": "pile", "count": "all"},
             "to": "hand", "reason": "put"}]


FORM_910 = {
    "id": "dm26ex2-spr002", "name": "世界竜皇 ボルシャック・ヒカリスマ",
    "types": ["creature"], "civs": ["light", "water", "fire"],
    "cost": 8, "power": 12500, "races": ["アーマード・ドラゴン"], "mana": 1,
    "text": TEXT_910,
    "keywords": ["speed_attacker", "triple_breaker"],
    "abilities": [
        _declare("hand"),
        _declare("shield"),
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self",
                  "via": "revolution_change"},
         "effect": _look()},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": _look()},
        {"kind": "replace", "optional": True,
         "when": {"event": "execute", "player": "opp",
                  "subject": {"filter": {"not_types": ["creature"]}}},
         "if": {"exists": {"zone": "shield", "owner": "you",
                           "filter": {"face_up": True}}},
         "instead": [
             {"op": "flip_face_down",
              "select": {"zone": "shield", "owner": "you",
                         "filter": {"face_up": True}, "count": 1}},
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
    "source": {"official": "dm26ex2-spr002", "review": "pending"},
}

FORMS = {"dm26ex2-spr002": FORM_910}


def test_pilot910_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot910_cards_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot910_cards_form_matches_proto():
    """提出形はプロト T1997 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1997")
    assert FORM_910["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text"):
        assert FORM_910[key] == proto[key], key


def test_pilot910_cards_registered():
    """ラウンド828で登録済み: converted にあり、rejects に無い。alias 付与も確認。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    found = [c for c in conv["cards"] if c["id"] == "dm26ex2-spr002"]
    assert len(found) == 1
    assert found[0]["source"]["aliases"] == ["dm26ex2-sprsec002",
                                             "dm26ex2-sprsec002cho"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm26ex2-spr002" for r in rows)
