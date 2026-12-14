# -*- coding: utf-8 -*-
"""第898弾の実カード側: dmex09-032「【削除】山札の裏側教えます【覚悟】」。

次のラウンドは FORM_898 をそのまま提出する。

条項:
- bazurenda {cost: 1, civs: []}（面の宣言。追加で [cc01] を好きな回数
  支払える）
- spell（{OL} 部分。山札の上から２枚を見る。そのうちの１枚を、山札の
  一番下に置く）— バズレンダで 1+追加支払い回数だけ繰り返される
- spell_after（「カードを１枚引く」。{OL} の外にあるため繰り返さない。
  解決中の1回限りで、解決後の移動より前に実行される）
- alias の見込みなし（partial の source.aliases は無し）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

TEXT_898 = ("バズレンダ [cc01] （この呪文のコストを支払う時、追加で [cc01] を"
            "好きな回数支払ってもよい。そうしたら、その{OL} 能力を１回と、追加で"
            " [cc01] 支払った回数、使う）\n"
            "{OL}自分の山札の上から２枚を見る。そのうちの１枚を、山札の一番下に置く。\n"
            "カードを１枚引く。")

FORM_898 = {
    "id": "dmex09-032", "name": "【削除】山札の裏側教えます【覚悟】",
    "types": ["spell"], "civs": ["water"], "cost": 2,
    "races": ["チームウェイブ"], "mana": 1,
    "bazurenda": {"cost": 1, "civs": []},
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 2,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "choose", "select": {"ref": "pile", "count": 1}, "as": "picked"},
        {"op": "move", "select": {"ref": "picked"}, "to": "deck",
         "reason": "put", "position": "bottom"},
    ],
    "spell_after": [{"op": "draw", "count": 1}],
    "text": TEXT_898,
    "source": {"official": "dmex09-032", "review": "pending"},
}

FORMS = {"dmex09-032": FORM_898}


def test_pilot898_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot898_cards_form_matches_json_schema():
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


def test_pilot898_cards_form_matches_proto():
    """提出形の spell / spell_after / bazurenda はプロト T1936 と同一。"""
    proto = find(PROTO, "T1936")
    assert FORM_898["spell"] == proto["spell"]
    assert FORM_898["spell_after"] == proto["spell_after"]
    assert FORM_898["bazurenda"] == proto["bazurenda"]


def test_pilot898_cards_registered():
    """ラウンド816で登録済み。converted にあり、rejects には無い。"""
    conv = (CONV.read_text(encoding="utf-8"))
    assert "dmex09-032" in conv
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex09-032" for r in rows)
