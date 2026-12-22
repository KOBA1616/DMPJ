# -*- coding: utf-8 -*-
"""第896弾の実カード側: dmex18-022「アカシック・パラレル」＋
dmex18-030「電磁無頼アカシック・サード」。

次のラウンドは FORM_896A / FORM_896B をそのまま提出する。

dmex18-022 の条項（1件）:
- trigger {when: {event: move, to: bz, subject: self}, effect: [become
  {select: {zone: bz, owner: opp, filter: {types: [creature]}},
   duration: until_next_opp_turn_end}]}
  ＋ trigger {when: {event: turn_start, player: you}, effect: [同じ become]}
  （「出た時、または自分のターンのはじめに」は多イベント when の先例が
  無いため誘発能力2本に分ける。確立形の合成）。
- partial は本条項以外完成済み（keywords double_breaker は partial に
  あり。round 側で補完するのは text＋abilities のみ）。

dmex18-030 の条項（1件）:
- trigger {when: {event: battle, subject: self}, effect: [reveal_until
  {filter: {types: [creature]}, as: revealed}, become {select:
  {ref: revealed}, duration: end_of_turn}, move {ref: revealed} →
  graveyard, move {ref: revealed_rest} → graveyard]}
  （「表向きにしたカードをすべて墓地に置く」ため hit も動かす。スナップ
  ショットは解決時に取ってあるので、モデルが墓地へ行ってもコピーは残る）。
- partial は text のみ。round 側で補完するのは text＋abilities のみ。
- alias の見込み: dmex18-030 の partial に aliases [dm13-019] あり
  （round 側で照合すること）。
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

TEXT_896A = ("このクリーチャーが出た時、または自分のターンのはじめに、相手の"
             "クリーチャーを１体選ぶ。次の相手のターンの終わりまで、このクリーチャー"
             "はその選んだクリーチャーになる。")
TEXT_896B = ("このクリーチャーがバトルする時、自分の山札の上から、クリーチャーが"
             "出るまでカードを表向きにする。そのターンの終わりまで、このクリーチャー"
             "は、表向きにされたクリーチャーになる。表向きにしたカードをすべて墓地に"
             "置く。")

BECOME_896A = {
    "op": "become",
    "select": {"zone": "bz", "owner": "opp",
               "filter": {"types": ["creature"]}},
    "duration": "until_next_opp_turn_end",
}

FORM_896A = {
    "id": "dmex18-022", "name": "アカシック・パラレル",
    "types": ["creature"], "civs": ["water"],
    "cost": 4, "power": 1000, "races": ["サイバーロード"], "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [copy.deepcopy(BECOME_896A)]},
        {"kind": "trigger",
         "when": {"event": "turn_start", "player": "you"},
         "effect": [copy.deepcopy(BECOME_896A)]},
    ],
    "text": TEXT_896A,
    "source": {"official": "dmex18-022", "review": "pending"},
}

FORM_896B = {
    "id": "dmex18-030", "name": "電磁無頼アカシック・サード",
    "types": ["creature"], "civs": ["water", "nature"],
    "cost": 2, "power": 1000,
    "races": ["サイバーロード", "ビーストフォーク"], "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle", "subject": "self"},
         "effect": [
             {"op": "reveal_until", "filter": {"types": ["creature"]},
              "as": "revealed"},
             {"op": "become", "select": {"ref": "revealed"},
              "duration": "end_of_turn"},
             {"op": "move", "select": {"ref": "revealed"},
              "to": "graveyard", "reason": "discard"},
             {"op": "move", "select": {"ref": "revealed_rest"},
              "to": "graveyard", "reason": "discard"},
         ]},
    ],
    "text": TEXT_896B,
    "source": {"official": "dmex18-030", "review": "pending"},
}

FORMS = {"dmex18-022": FORM_896A, "dmex18-030": FORM_896B}


def test_pilot896_cards_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot896_cards_form_matches_json_schema():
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


def test_pilot896_cards_form_matches_proto():
    """提出形の become 条項はプロト T1925／T1928 と同一。"""
    assert FORM_896A["abilities"][0]["effect"] == \
        find(PROTO, "T1925")["abilities"][0]["effect"]
    assert FORM_896B["abilities"][0]["effect"] == \
        find(PROTO, "T1928")["abilities"][0]["effect"]


def test_pilot896_cards_registered():
    """ラウンド814で登録済み：converted にあり、rejects には無い。"""
    import yaml
    conv = {"cards": all_cards(CONV)}  # 読み直し回避: _conv_cache（1プロセス1回パース）
    conv_by_id = {c["id"]: c for c in conv["cards"]}
    rows = [json.loads(l) for l in
            REJECTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    rej = {r["id"]: r.get("gaps") for r in rows}
    for did, form in FORMS.items():
        assert did in conv_by_id
        assert did not in rej
        reg = conv_by_id[did]
        for key, val in form.items():
            if key == "source":
                continue
            assert reg[key] == val, (did, key)
    assert conv_by_id["dmex18-030"]["source"].get("aliases") == ["dm13-019"]
