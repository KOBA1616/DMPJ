# -*- coding: utf-8 -*-
"""第900弾の実カード側: dmex19-m12「勝熱龍主 モモキング」。

次のラウンドは FORM_900 をそのまま提出する（補完は text＋abilities のみ）。

条項:
- 出た時誘発（partial に完成済み）: 山札上4枚を見てジョーカーズ1枚を
  手札へ、残りを好きな順序で山札の下へ（ENTER_900）。
- ブレイク誘発（第900弾の新規語彙 cost_may の `via` 限定）:
  trigger {when: {event: break, subject: self}, effect: [modify
  {select: {zone: hand, owner: you, filter: {types: [creature]}},
  duration: end_of_turn, dynamic: true,
  mod: {cost_may: {amount: 2, min: 1, once: true, via: kirifudash}}}]}
  （「このクリーチャーがシールドをブレイクした時、このターン中、自分が
  次に使う「キリフダッシュ」能力のコストを最大２少なくしてもよい。
  ただし、コストは１以下にはならない」）
- alias の見込み: dmex13-km1（partial の source.aliases。real /
  real_akashic / proto / converted に独自行なし。round 側で照合すること）。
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

TEXT_900 = ("スピードアタッカー\n"
            "このクリーチャーが出た時、自分の山札の上から４枚を見る。その中からジョーカーズを１枚相手に見せ、手札に加えてもよい。残りを好きな順序で山札の下に置く。\n"
            "このクリーチャーがシールドをブレイクした時、このターン中、自分が次に使う「キリフダッシュ」能力のコストを最大２少なくしてもよい。ただし、コストは１以下にはならない。")

ENTER_900 = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 4,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "may", "body": [
            {"op": "choose",
             "select": {"ref": "pile",
                        "filter": {"races": ["ジョーカーズ"]}, "count": 1},
             "as": "pick"},
            {"op": "move", "select": {"ref": "pick"}, "to": "hand",
             "reason": "put"}]},
        {"op": "move", "select": {"ref": "pile", "count": "all"},
         "to": "deck", "reason": "put", "position": "bottom",
         "order": "choose"},
    ],
}

BREAK_900 = {
    "kind": "trigger",
    "when": {"event": "break", "subject": "self"},
    "effect": [
        {"op": "modify",
         "select": {"zone": "hand", "owner": "you",
                    "filter": {"types": ["creature"]}},
         "duration": "end_of_turn", "dynamic": True,
         "mod": {"cost_may": {"amount": 2, "min": 1, "once": True,
                              "via": "kirifudash"}}},
    ],
}

FORM_900 = {
    "id": "dmex19-m12", "name": "勝熱龍主 モモキング",
    "types": ["creature"], "civs": ["fire", "nature"],
    "cost": 4, "power": 5000,
    "races": ["ヒーロー・ドラゴン", "ジョーカーズ", "チーム切札"],
    "mana": 1, "keywords": ["speed_attacker"],
    "abilities": [copy.deepcopy(ENTER_900), copy.deepcopy(BREAK_900)],
    "text": TEXT_900,
    "source": {"official": "dmex19-m12", "review": "pending",
               "aliases": ["dmex13-km1"]},
}

FORMS = {"dmex19-m12": FORM_900}


def test_pilot900_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot900_cards_form_matches_json_schema():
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


def test_pilot900_cards_form_matches_proto():
    """提出形はプロト T1941 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1941")
    assert FORM_900["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "power", "races", "mana",
                "keywords", "text"):
        assert FORM_900[key] == proto[key], key


def test_pilot900_cards_registered():
    """ラウンド818で登録済み。converted に1件のみで、alias dmex13-km1
    が付与され、rejects には残っていない。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex19-m12" for r in rows)
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    found = [c for c in conv["cards"] if c["id"] == "dmex19-m12"]
    assert len(found) == 1
    assert found[0]["source"]["aliases"] == ["dmex13-km1"]
    assert found[0]["abilities"] == FORM_900["abilities"]
