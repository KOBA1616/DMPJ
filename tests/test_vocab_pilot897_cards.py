# -*- coding: utf-8 -*-
"""第897弾の実カード側: dm25ex3-rp4002「謎の存在 メモッタ」。

次のラウンドは FORM_897 をそのまま提出する。

条項（2件）:
- replace {optional: true, continue: true,
  when: {event: move, to: bz, subject: self},
  instead: [become {select: {zone: bz, owner: opp,
  filter: {types: [creature]}}, duration: end_of_turn}]}
  （「このクリーチャーが出る時、相手のクリーチャーを１体選んでもよい。
  そうしたら、このクリーチャーはそのクリーチャーとして出る。このターンの
  終わりまで、このクリーチャーはその選んだクリーチャーである。」。
  割り込み型の出場置換。instead で move を書き直さないため出場理由・
  unpaid・tapped が保たれ、モデルの「出た時」誘発も発火する）
- trigger {when: {event: turn_start, player: you},
  effect: [may {body: [become（同上）]}]}
  （「自分のターンのはじめに、相手のクリーチャーを１体選んでもよい。
  そうしたら、このターンの終わりまで、このクリーチャーはその選んだ
  クリーチャーになる。」）
- partial は abilities 未構築のため、round 側で補完するのは text＋abilities。
  keywords は partial の [s_trigger] をそのまま使う。
- alias の見込み: dm25rp4-002（partial の source.aliases。real /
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

TEXT_897 = ("S・トリガー\n"
            "このクリーチャーが出る時、相手のクリーチャーを１体選んでもよい。"
            "そうしたら、このクリーチャーはそのクリーチャーとして出る。このターン"
            "の終わりまで、このクリーチャーはその選んだクリーチャーである。\n"
            "自分のターンのはじめに、相手のクリーチャーを１体選んでもよい。"
            "そうしたら、このターンの終わりまで、このクリーチャーはその選んだ"
            "クリーチャーになる。")

BECOME_897 = {
    "op": "become",
    "select": {"zone": "bz", "owner": "opp",
               "filter": {"types": ["creature"]}},
    "duration": "end_of_turn",
}

FORM_897 = {
    "id": "dm25ex3-rp4002", "name": "謎の存在 メモッタ",
    "types": ["creature"], "civs": ["water"], "cost": 6, "power": 2000,
    "races": ["???"], "mana": 1, "keywords": ["s_trigger"],
    "abilities": [
        {"kind": "replace", "optional": True, "continue": True,
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "instead": [copy.deepcopy(BECOME_897)]},
        {"kind": "trigger",
         "when": {"event": "turn_start", "player": "you"},
         "effect": [{"op": "may", "body": [copy.deepcopy(BECOME_897)]}]},
    ],
    "text": TEXT_897,
    "source": {"official": "dm25ex3-rp4002", "review": "pending"},
}

FORMS = {"dm25ex3-rp4002": FORM_897}


def test_pilot897_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot897_cards_form_matches_json_schema():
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


def test_pilot897_cards_form_matches_proto():
    """提出形の2能力はプロト T1931 と同一。"""
    assert FORM_897["abilities"] == find(PROTO, "T1931")["abilities"]


def test_pilot897_cards_still_rejected():
    """ラウンド815で対象を登録済み。gaps は [copy_become] のみだった。
    alias dm25rp4-002 が付与されている。"""
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dm25ex3-rp4002" for r in rows)
    assert not any(r["id"] == "dm25rp4-002" for r in rows)
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    entry = next(c for c in conv["cards"] if c["id"] == "dm25ex3-rp4002")
    assert entry["source"].get("aliases") == ["dm25rp4-002"]
