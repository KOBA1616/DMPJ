# -*- coding: utf-8 -*-
"""第908弾の実カード側: dmex19-m37「オラマッハ・ザ・ジョニー」。

次のラウンド826は FORM_908 をそのまま提出する（補完は text＋abilities のみ）。
partial は無い（pure spell_counter）。alias の見込み: なし。
real / proto / converted に「オラマッハ・ザ・ジョニー」の言及は
rejects の本行と by_product/ex19.jsonl の公式行のみ（ラウンド側で照合すること）。
stale 除去の見込み: なし。

条項:
- T・ブレイカー: keywords: [triple_breaker]。
- マスター・マッハファイター（dm22rp1-071 の確立形）: trigger {move to bz,
  subject: self} → modify self allow attack_creature other {tapped: false},
  duration end_of_turn。
- 出た時マナ回収: trigger {move to bz, subject: self} → move {zone: mana,
  owner: you, count: 1} → hand, reason: return。
- バトル勝利時（dm23-007 の確立形）: trigger {event: battle_win,
  subject: self} → untap self ＋ break {player: opp, count: 1}。
- 呪文カウンター（第892/905/906弾の execute 置換形＋第908弾の拡張）:
  replace {when: {event: execute, player: opp, subject: {filter: {types:
  [spell]}}}, if: {exists: {zone: hand, owner: you, filter: {races:
  [ジョーカーズ], cost_eq_ref: {ref: event.subject}}}}, optional: true,
  instead: [move {select: {zone: hand, owner: you, filter: 同上, count: 1}}
  → graveyard (discard), move {ref: event.subject} → graveyard (put)]}。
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

TEXT_908 = ("T・ブレイカー\n"
            "マスター・マッハファイター（このクリーチャーは、出たターンの間、タップまたはアンタップしているクリーチャーを攻撃できる。このターン、このクリーチャーがバトルに勝った時、アンタップし、相手のシールドを１つブレイクする）\n"
            "このクリーチャーが出た時、カードを１枚自分のマナゾーンから手札に戻す。\n"
            "相手が呪文を唱えた時、その呪文とコストが同じジョーカーズ・カードを１枚、自分の手札から捨ててもよい。そうしたら、その呪文は効果を失う。")

JOKERS_COST_FILTER = {"races": ["ジョーカーズ"],
                      "cost_eq_ref": {"ref": "event.subject"}}

REPLACE_908 = {
    "kind": "replace",
    "when": {"event": "execute", "player": "opp",
             "subject": {"filter": {"types": ["spell"]}}},
    "if": {"exists": {"zone": "hand", "owner": "you",
                      "filter": copy.deepcopy(JOKERS_COST_FILTER)}},
    "optional": True,
    "instead": [
        {"op": "move",
         "select": {"zone": "hand", "owner": "you",
                    "filter": copy.deepcopy(JOKERS_COST_FILTER), "count": 1},
         "to": "graveyard", "reason": "discard"},
        {"op": "move", "select": {"ref": "event.subject"},
         "to": "graveyard", "reason": "put"},
    ],
}

FORM_908 = {
    "id": "dmex19-m37", "name": "オラマッハ・ザ・ジョニー",
    "types": ["creature"], "civs": ["nature"], "cost": 8, "mana": 1,
    "power": 13000, "races": ["ジョーカーズ"],
    "keywords": ["triple_breaker"], "text": TEXT_908,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"allow": [{"action": "attack_creature",
                                        "other": {"tapped": False}}]},
                     "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "mana", "owner": "you", "count": 1},
                     "to": "hand", "reason": "return"}]},
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "effect": [{"op": "untap", "select": {"ref": "self"}},
                    {"op": "break", "player": "opp", "count": 1}]},
        copy.deepcopy(REPLACE_908),
    ],
    "source": {"official": "dmex19-m37", "review": "pending"},
}

FORMS = {"dmex19-m37": FORM_908}


def test_pilot908_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot908_cards_form_matches_json_schema():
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


def test_pilot908_cards_form_matches_proto():
    """提出形はプロト T1984 と同一（id・name・source を除く全項目）。"""
    proto = find(PROTO, "T1984")
    assert FORM_908["abilities"] == proto["abilities"]
    for key in ("types", "civs", "cost", "mana", "power", "races",
                "keywords", "text"):
        assert FORM_908[key] == proto[key], key


def test_pilot908_cards_registered():
    """ラウンド826で登録済み: converted にあり、rejects には無い。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    found = [c for c in conv["cards"] if c["id"] == "dmex19-m37"]
    assert len(found) == 1
    assert found[0]["abilities"] == FORM_908["abilities"]
    assert found[0]["text"] == FORM_908["text"]
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not any(r["id"] == "dmex19-m37" for r in rows)
