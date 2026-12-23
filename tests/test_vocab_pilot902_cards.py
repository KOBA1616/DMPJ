# -*- coding: utf-8 -*-
"""第902弾の実カード側: dmpcd02-b10「魔弾ロマノフ・ストライク」。

次のラウンドは FORM_902 をそのまま提出する（補完は text＋abilities のみ）。

条項: 呪文全体が第902弾の新規語彙 cond 原子 cast_via_named 1つ。
「相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーのパワーを
－5000する。自分の《邪眼皇ロマノフI世》の能力を使って、この呪文を墓地
から唱えたら、このターン、相手の他のクリーチャーすべてのパワーを－5000
する。」
- alias の見込み: dm29-029、dmc58-012（partial の source.aliases 記載。
  real／real_akashic／proto／converted に独自行が無いことを提出前に照合
  すること）。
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

TEXT_902 = ("相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーのパワーを"
            "－5000する。\n自分の《邪眼皇ロマノフI世》の能力を使って、この呪文を"
            "墓地から唱えたら、このターン、相手の他のクリーチャーすべてのパワーを"
            "－5000する。")

FORM_902_SPELL = [
    {"op": "choose",
     "select": {"zone": "bz", "owner": "opp", "filter": {"types": ["creature"]}, "count": 1},
     "as": "target"},
    {"op": "modify",
     "select": {"ref": "target"},
     "mod": {"power": -5000},
     "duration": "end_of_turn"},
    {"op": "if",
     "cond": {"cast_via_named": {"name": "邪眼皇ロマノフI世", "from": "graveyard"}},
     "then": [{"op": "modify",
               "select": {"zone": "bz", "owner": "opp", "filter": {"types": ["creature"]},
                          "count": "all", "exclude": {"ref": "target"}},
               "mod": {"power": -5000},
               "duration": "end_of_turn"}]},
]

FORM_902 = {
    "id": "dmpcd02-b10", "name": "魔弾ロマノフ・ストライク",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 5, "mana": 1, "races": ["ナイト"],
    "spell": FORM_902_SPELL,
    "text": TEXT_902,
    "source": {"official": "dmpcd02-b10", "review": "pending"},
}

FORMS = {"dmpcd02-b10": FORM_902}


def test_pilot902_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot902_cards_form_matches_json_schema():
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


def test_pilot902_cards_form_matches_proto():
    """提出形はプロト T1955 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1955")
    assert FORM_902["spell"] == proto["spell"]
    for key in ("types", "civs", "cost", "mana", "races", "text"):
        assert FORM_902[key] == proto[key], key


def test_pilot902_cards_registered():
    """ラウンド820で登録済み。converted にあり、rejects に無い。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = next(c for c in conv["cards"] if c["id"] == "dmpcd02-b10")
    assert reg["source"]["aliases"] == ["dm29-029", "dmc58-012"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmpcd02-b10" for r in rows)
