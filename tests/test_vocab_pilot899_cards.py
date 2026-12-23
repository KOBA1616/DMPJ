# -*- coding: utf-8 -*-
"""第899弾の実カード側: dm25rp4-025「デル・フィンの虹勲章」。

次のラウンドは FORM_899 をそのまま提出する。

条項（出た時誘発）:
- trigger {when: {event: move, to: bz, subject: self},
  effect: [choose {as: keep_you, zone: bz, owner: you, count: 1},
  choose {as: keep_opp, zone: bz, owner: opp, chooser: opp, count: 1},
  together [move {zone: bz, owner: you, count: all,
  exclude: {ref: keep_you}} → mana,
  move {zone: bz, owner: opp, count: all, exclude: {ref: keep_opp}}
  → mana]]}
  （「このタマシードが出た時、各プレイヤーは自身のクリーチャーを１体選び、
  残りの自身のクリーチャーをすべて持ち主のマナゾーンに置く」。確立形の合成:
  dm22rp2x-039 の choose＋exclude、dm24bd6-035 の「選ばなかった残り」、
  together による同時移動。ドリフトで新規語彙なし）
- partial の他条項はそのまま使う: static {choukon: true, grant:
  [unblockable]}（超魂X）、replace {execute 置換}（第892弾の T1903 形）。
  keywords は partial の [shinka_rise, unblockable] をそのまま使う。
- alias の見込み: promoy24-109（partial の source.aliases。real /
  real_akashic / proto / converted に独自行なし。by_product では同名の
  別版。round 側で照合すること）。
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

TEXT_899 = ("シンカライズ（このタマシードがクリーチャーであるかのように、この上に進化クリーチャーを置いてもよい）\n"
            "このタマシードが出た時、各プレイヤーは自身のクリーチャーを１体選び、残りの自身のクリーチャーをすべて持ち主のマナゾーンに置く。\n"
            "超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\n"
            "このクリーチャーはブロックされない。\n"
            "各ターンに１度、相手がクリーチャーではないカードを実行する時、このエレメントがタップしていれば、かわりにそのカードを持ち主のマナゾーンに置いてもよい。")

ENTER_899 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "choose", "as": "keep_you",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "choose", "as": "keep_opp",
         "select": {"zone": "bz", "owner": "opp", "chooser": "opp",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "together", "body": [
            {"op": "move",
             "select": {"zone": "bz", "owner": "you",
                        "filter": {"types": ["creature"]},
                        "count": "all", "exclude": {"ref": "keep_you"}},
             "to": "mana", "reason": "put"},
            {"op": "move",
             "select": {"zone": "bz", "owner": "opp",
                        "filter": {"types": ["creature"]},
                        "count": "all", "exclude": {"ref": "keep_opp"}},
             "to": "mana", "reason": "put"},
        ]},
    ],
}

FORM_899 = {
    "id": "dm25rp4-025", "name": "デル・フィンの虹勲章",
    "types": ["tamaseed"], "civs": ["light", "water", "nature"],
    "cost": 6, "mana": 1,
    "races": ["アポロニア・ドラゴン", "フュージョナー"],
    "keywords": ["shinka_rise", "unblockable"],
    "abilities": [
        copy.deepcopy(ENTER_899),
        {"kind": "static", "choukon": True, "affects": "self",
         "mod": {"grant": ["unblockable"]}},
        {"kind": "replace", "optional": True, "once_per_turn": True,
         "if": {"tapped": True},
         "when": {"event": "execute", "player": "opp",
                  "subject": {"filter": {"not_types": ["creature"]}}},
         "instead": [{"op": "move", "select": {"ref": "event.subject"},
                      "to": "mana", "reason": "put"}]},
    ],
    "text": TEXT_899,
    "source": {"official": "dm25rp4-025", "review": "pending",
               "aliases": ["promoy24-109"]},
}

FORMS = {"dm25rp4-025": FORM_899}


def test_pilot899_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot899_cards_form_matches_json_schema():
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


def test_pilot899_cards_form_matches_proto():
    """提出形の3能力はプロト T1940 と同一。"""
    assert FORM_899["abilities"] == find(PROTO, "T1940")["abilities"]


def test_pilot899_cards_still_rejected():
    """ラウンド817で登録済み。gaps は [keep_selection_destroy_rest] のみだった。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = next(c for c in conv["cards"] if c["id"] == "dm25rp4-025")
    assert reg["source"].get("aliases") == ["promoy24-109"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm25rp4-025" for r in rows)
