"""語彙パイロット第455弾（cards 側）:
first_time_tap — 対象は pure 2件全件:
dmr06-015 偽りの名 シデン・ラゴン /
dmr08-017 真実の名 ニドギリ・ラゴン。

「各ターン、このクリーチャーがはじめてタップした時」
は第2弾で導入され第105弾で tap イベントに適用された
確立形 trigger {first_time: true, when: {event: tap,
subject: self}} で表せる＝ドリフト（追加語彙なし）。
rejects 側の gap 名と partial の notes（「ターン内
初タップの照合を表す語彙が無い」）は第105弾以前の
古い記録。

提出形はいずれも partial の骨格（text 公式全文、
keywords 完備）に trigger 1件を足し、unsupported を
外したもの:
- dmr06-015: trigger {first_time: true, when:
  {event: tap, subject: self}, effect: [choose
  {select: {zone: deck, owner: you, from_top: 1,
  count: 1}, as: top, reveal: true}, if {exists:
  {ref: top, filter: {race_has: アンノウン}}} then:
  [move {select: {ref: top}, to: hand,
  reason: draw}, may [untap {select: {ref: self}}]]]}
- dmr08-017: trigger {first_time: true, when:
  {event: tap, subject: self}, effect: [untap
  {select: {ref: self}}]}（第105弾の形そのまま。
  登録済み dm24rp1-043 / dmc67-001 と同一文面・同形）

**補完あり: 両件とも abilities のみ**
（text・keywords の補完なし）。

alias: どちらも無し（identity 実測で canon は
対象自身、aliases_for は空）。
登録ブロッカーの確認: rule_convert.split（対象行）
はいずれも（キーワード, 本条項の原文, []）を返し、
定型所有はキーワードのみ＝ツール側ブロッカーなし。

ラウンド489で2件とも登録済み（ファミリー完全解消）。
本ファイルは登録形の固定に書き換えた。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot455 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, TEXT_A, TEXT_B,
    TRIGGER_A, TRIGGER_B)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "first_time_tap"
CASES = (
    ("dmr06-015", FORM_A, NAME_A, TEXT_A, "T1266", "r06", TRIGGER_A),
    ("dmr08-017", FORM_B, NAME_B, TEXT_B, "T1265", "r08", TRIGGER_B),
)


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド489で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target, form, name, text, tid, product, trigger in CASES:
        assert target not in ids
        c = find(CONVERTED, target)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items() if k != "source"} == form
        # abilities は書かれた形で trigger 1件ちょうど
        assert c["abilities"] == [trigger]
        assert c["keywords"] == form["keywords"]
        assert c["text"] == text  # text は公式全文
        assert not (c.get("source") or {}).get("unsupported")
        # alias は付かない
        assert not (c.get("source") or {}).get("aliases")


def test_alias_and_canon():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    for target, form, name, text, tid, product, trigger in CASES:
        assert canon_id(target) == target
        assert aliases_for(name, target) == []
        # real 系・proto のいずれにも未登録（登録先は converted のみ）
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), target) is None, f
        assert find(str(PROTO), target) is None
        assert find(CONVERTED, target) is not None
    assert ids  # rejects は読めている


def test_submit_forms_parse_and_match_proto():
    for target, form, name, text, tid, product, trigger in CASES:
        submit = {"id": target, **form}
        d = parse_card(copy.deepcopy(submit), TABLES)
        trigs = [ab for ab in d.abilities if ab["kind"] == "trigger"]
        assert len(trigs) == 1
        assert trigs[0]["first_time"] is True
        assert trigs[0]["when"] == {"event": "tap", "subject": "self"}
        assert trigs[0]["effect"] == trigger["effect"]
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            assert proto[k] == form[k], (tid, k)


def test_official_row_consistency():
    for target, form, name, text, tid, product, trigger in CASES:
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{product}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == target)
        assert off["name"] == name
        assert off["text"] == text
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert off["race"] == "/".join(form["races"])
        assert "はじめてタップした時" in off["text"]
