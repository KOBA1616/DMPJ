# -*- coding: utf-8 -*-
"""第889弾の実カード側: dm22ex1-079「ドンドン選べナウ」。

ラウンド807で登録済み。登録後の確認（FORM_889 の parse＋schema＋
registered＋spell 一致）は本ファイルで行う。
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

TEXT_889 = ("自分の山札の上から５枚を表向きにする。相手はその５枚を２つの束に分ける。"
            "自分は一方の束を手札に加え、もう一方を墓地に置く。")

FORM_889 = {
    "id": "dm22ex1-079", "name": "ドンドン選べナウ",
    "types": ["spell"], "civs": ["water"],
    "cost": 4, "mana": 1,
    "text": TEXT_889,
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 5,
                    "look": True, "count": "all"},
         "as": "pile", "reveal": True},
        {"op": "choose",
         "select": {"ref": "pile", "chooser": "opp", "look": True,
                    "count": "any"},
         "as": "pile_a"},
        {"op": "modal", "modes": [
            [{"op": "move", "select": {"ref": "pile_a", "count": "all"},
              "to": "hand", "reason": "return"},
             {"op": "move", "select": {"ref": "pile", "count": "all"},
              "to": "graveyard", "reason": "put"}],
            [{"op": "move", "select": {"ref": "pile_a", "count": "all"},
              "to": "graveyard", "reason": "put"},
             {"op": "move", "select": {"ref": "pile", "count": "all"},
              "to": "hand", "reason": "return"}],
         ]},
    ],
    "source": {"official": "dm22ex1-079", "review": "pending"},
}


def test_pilot889_cards_parse():
    assert parse_card(copy.deepcopy(FORM_889), TABLES) is not None


def test_pilot889_cards_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_889)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot889_cards_spell_matches_proto():
    """提出形の spell は T1898 の spell と同一。
    次のラウンドはこの形をそのまま提出する。"""
    assert FORM_889["spell"] == find(PROTO, "T1898")["spell"]


def test_pilot889_cards_registered():
    """登録後: dm22ex1-079 は converted にあり、rejects に無い（ラウンド807）。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dm22ex1-079" for c in conv["cards"])
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm22ex1-079" for r in rows)
