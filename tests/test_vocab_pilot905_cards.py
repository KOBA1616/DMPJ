# -*- coding: utf-8 -*-
"""第905弾の実カード側: promoy20-073「王来文具ケシキング」。

次のラウンドは FORM_905 をそのまま提出する（補完は text＋abilities のみ）。
partial は power・races・keywords が銀行済みで、無視条項以外は完成している。

条項:
- ブロッカー（partial の keywords に銀行済み）。
- 呪文の効果の無視（第905弾のドリフト形）: replace {when: {event:
  execute, player: opp, subject: {filter: {types: [spell]}}},
  if: {is_turn: opp}, optional: true, instead: [move {ref: self} →
  deck bottom, move {ref: event.subject} → graveyard]}
  （「相手のターン中、相手の呪文の効果が実行される時、このクリーチャー
  を山札の下に置いてもよい。そうしたら、その呪文の効果を無視する」）。
- 攻撃不可の無視（第765弾の既存 mod）: static {affects: {zone: bz,
  owner: you, filter: {types: [creature]}}, mod:
  {ignore_cannot_attack: "player"}}
  （「自分のクリーチャーの持つ、相手プレイヤーを攻撃できない能力を
  すべて無視する」）。
- alias の見込み: なし。real / real_akashic / proto / converted に
  promoy20-073 の独自行はなく、「ケシキング」の言及は rejects の
  本行のみ（round 側で照合すること）。
- stale 除去の見込み: promoy12-090（gap climax_dorongo）は登録済み
  dmr12-028 の alias として解消済みの stale 行。本弾で実測確認済み。
  ラウンド側で除去すること。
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

TEXT_905 = ("ブロッカー（このクリーチャーをタップして、相手クリーチャーの攻撃先をこのクリーチャーに変更してもよい）\n"
            "相手のターン中、相手の呪文の効果が実行される時、「ノーン!!」と叫びながらこのクリーチャーを山札の下に置いてもよい。そうしたら、その呪文の効果を無視する。\n"
            "自分のクリーチャーの持つ、相手プレイヤーを攻撃できない能力をすべて無視する。")

REPLACE_905 = {
    "kind": "replace",
    "when": {"event": "execute", "player": "opp",
             "subject": {"filter": {"types": ["spell"]}}},
    "if": {"is_turn": "opp"}, "optional": True,
    "instead": [{"op": "move", "select": {"ref": "self"}, "to": "deck",
                 "position": "bottom", "reason": "put"},
                {"op": "move", "select": {"ref": "event.subject"},
                 "to": "graveyard", "reason": "put"}],
}

STATIC_905 = {
    "kind": "static",
    "affects": {"zone": "bz", "owner": "you",
                "filter": {"types": ["creature"]}},
    "mod": {"ignore_cannot_attack": "player"},
}

FORM_905 = {
    "id": "promoy20-073", "name": "王来文具ケシキング",
    "types": ["creature"], "civs": ["light"], "cost": 5, "mana": 1,
    "power": 5000, "races": ["ジョーカーズ", "ジョーカース"],
    "keywords": ["blocker"], "text": TEXT_905,
    "abilities": [copy.deepcopy(REPLACE_905), copy.deepcopy(STATIC_905)],
    "source": {"official": "promoy20-073", "review": "pending"},
}

FORMS = {"promoy20-073": FORM_905}


def test_pilot905_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot905_cards_form_matches_json_schema():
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


def test_pilot905_cards_form_matches_proto():
    """提出形はプロト T1974 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1974")
    assert FORM_905["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text"):
        assert FORM_905[key] == proto[key], key


def test_pilot905_cards_registered():
    """ラウンド823で登録済み。converted にあり、rejects に無い。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    reg = next(c for c in conv["cards"] if c["id"] == "promoy20-073")
    assert reg == FORM_905
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "promoy20-073" for r in rows)
