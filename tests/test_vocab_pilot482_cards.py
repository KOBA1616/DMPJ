"""語彙パイロット第482弾（cards 側）:
exclude_ref（pure 3件全件）— 対象:
- dmex14-s04 世界獣龍 テライグニス・アクアエル
  （proto T1319 型、alias 無し）
- dmex14-027 遅丸の鎖 アチョーボア
  （proto T1320 型、alias 無し）
- dm30-014 影武者 ソウル・ブリンガー
  （proto T1321 型、alias 無し）

形は tests/test_vocab_pilot482.py の FORM 群
参照（ドリフト: selector の exclude〔C1 U35〕
＋アバレチェーン〔第28弾〕＋ crossed 置換の
確立形。追加語彙・エンジン変更なし）。

ラウンド516で登録済み（新規登録3件・alias
畳み込み0件・差し戻し0・stale 0。converted
10,491→10,494 / rejects 1,813→1,810、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
exclude_ref は完全解消。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う
（第319弾以降の作法）。
"""
import copy
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot482 import (  # noqa: E402
    FORMS, _cid, _defns, _drive)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "exclude_ref"
TARGETS = {"dmex14-s04": (FORMS["dmex14-s04"], "T1319",
                          "ex14.jsonl"),
           "dmex14-027": (FORMS["dmex14-027"], "T1320",
                          "ex14.jsonl"),
           "dm30-014": (FORMS["dm30-014"], "T1321",
                        "30.jsonl")}
ALIASES = {}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_target_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []  # pure は完全解消
    for tid, (form, _t, _f) in TARGETS.items():
        assert tid not in ids  # 漏れ0
        a = find(CONVERTED, tid)
        assert a is not None
        assert {k: v for k, v in a.items() if k != "source"} == \
            {"id": tid, **{k: v for k, v in form.items()
                           if k != "id"}}
        assert not (a.get("source") or {}).get("unsupported")
        assert (a.get("source") or {}).get("aliases") == \
            ALIASES.get(tid)


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == []


def test_not_registered_anywhere_else():
    for tid in TARGETS:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, (form, tid_proto, _f) in TARGETS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        proto = proto_card(tid_proto)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities",
                  "spell"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        if form.get("power"):
            assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        if form.get("races"):
            assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def test_registered_tera_cip_tap_others(rules):
    """登録済みテライグニス: 出た時、選んだ
    １体以外をすべてタップする。"""
    e = _build(rules,
               {"hand": ["dmex14-s04"], "bz": ["T001"],
                "mana": ["T211"] + ["T001"] * 6},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _drive(e, play="dmex14-s04", choose_defn="T001",
           stop=lambda e: e.s.cards[_cid(e, "bz", "T008", 1)].tapped)
    assert e.s.cards[_cid(e, "bz", "T001", 0)].tapped is False
    assert e.s.cards[_cid(e, "bz", "dmex14-s04", 0)].tapped is True
    assert e.s.cards[_cid(e, "bz", "T008", 1)].tapped is True


def test_registered_soul_replace(rules):
    """登録済みソウル・ブリンガー: クロス先が
    破壊される時、かわりに他のクリーチャーを
    破壊する。"""
    e = _build(rules,
               {"bz": ["dm30-014", "T001", "T005"]},
               {"hand": ["T056"], "mana": ["T008"] * 3})
    gear = _cid(e, "bz", "dm30-014", 0)
    host = _cid(e, "bz", "T001", 0)
    e.s.cards[gear].crossed = e.s.ref(host)
    assert e.chars_ro(host)["power"] == 4000
    _drive(e, play="T056", choose_seq=["T001", "T005"],
           stop=lambda e: "T005" in _defns(e, "graveyard", 0))
    assert "T005" in _defns(e, "graveyard", 0)
    assert "T001" in _defns(e, "bz", 0)
    assert "dm30-014" in _defns(e, "bz", 0)
