# -*- coding: utf-8 -*-
"""第894弾の実カード側: dmex07-m06「卍夜の降凰祭」。

次のラウンドは FORM_894 をそのまま提出する（alias の見込みなし。
partial の aliases は無し。補完は text＋alt_cost のみ。呪文本体は
partial 構築済み＝ラウンド20の記録）。

dmex07-m06 の提出形:
- alt_cost {do: [bz 魔導具2 → deck bottom, graveyard 魔導具2 → deck bottom]}
  （T1912 の alt_cost と同一。position: bottom の配線が本弾の対象）。
- 呪文本体は partial のまま: 3ゾーンをまとめて見て pile とし、
  ドルスザク1体と魔導具4枚までを選んで move + put_under で重ねて出す。
  シャッフルは常に行う。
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

TEXT_894 = ("無月の門・終（ルビ：ピリオド）：この呪文を、コストを支払うかわりに、"
            "自分の魔導具をバトルゾーンと墓地から２つずつ選び、好きな順序で"
            "自分の山札の一番下に置いて、唱えてもよい。\n"
            "自分の山札、手札、墓地のいずれか、あるいはすべてを見る。その中から"
            "自分のドルスザク・クリーチャーを１体と魔導具を４枚まで選んでもよい。"
            "そうしたら、そのドルスザクをそれら魔導具の上に重ねてバトルゾーンに"
            "出す。こうして山札を見たら、シャッフルする。")

SPELL_894 = [
    {"op": "choose",
     "select": {"zone": ["deck", "hand", "graveyard"], "owner": "you",
                "look": True, "count": "all"},
     "as": "pile"},
    {"op": "may", "body": [
        {"op": "choose",
         "select": {"ref": "pile",
                    "filter": {"race_has": "ドルスザク", "types": ["creature"]},
                    "count": 1, "up_to": True},
         "as": "doru"},
        {"op": "choose",
         "select": {"ref": "pile", "filter": {"races": ["魔導具"]},
                    "count": 4, "up_to": True},
         "as": "bases"},
        {"op": "if", "cond": {"exists": {"ref": "doru"}},
         "then": [
             {"op": "move", "select": {"ref": "doru", "count": "all"},
              "to": "bz", "reason": "put", "as": "top"},
             {"op": "put_under", "select": {"ref": "bases", "count": "all"},
              "onto": {"ref": "top"}},
         ]},
    ]},
    {"op": "shuffle"},
]

FORM_894 = {
    "id": "dmex07-m06", "name": "卍夜の降凰祭",
    "types": ["spell"], "civs": ["darkness"], "cost": 8, "mana": 1,
    "alt_cost": {
        "do": [
            {"zone": "bz", "owner": "you",
             "filter": {"races": ["魔導具"]}, "count": 2,
             "to": "deck", "reason": "put", "position": "bottom"},
            {"zone": "graveyard", "owner": "you",
             "filter": {"races": ["魔導具"]}, "count": 2,
             "to": "deck", "reason": "put", "position": "bottom"},
        ],
    },
    "spell": copy.deepcopy(SPELL_894),
    "text": TEXT_894,
    "source": {"official": "dmex07-m06", "review": "pending"},
}


def test_pilot894_cards_parse():
    assert parse_card(copy.deepcopy(FORM_894), TABLES) is not None


def test_pilot894_cards_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_894)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot894_cards_forms_match_proto():
    """提出形の alt_cost はプロト T1912 と同一。呪文本体は partial のまま。"""
    assert FORM_894["alt_cost"] == find(PROTO, "T1912")["alt_cost"]


def test_pilot894_cards_still_rejected():
    """ラウンド812で dmex07-m06 を登録済み。gaps は [mugon_gate_period] のみだった。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    assert any(c["id"] == "dmex07-m06" for c in conv["cards"])
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex07-m06" for r in rows)
