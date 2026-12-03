"""語彙パイロット第490弾（cards 側）:
exile_filter（エグザイルではない
クリーチャーを選ぶ、pure 1件）— 対象:
- dmd13-003 裂竜の鉄槌 ヨルムンガルド
  （proto T1341 型、alias 無し）

形は tests/test_vocab_pilot490.py の
FORM 群参照（ドリフト: filter の
not_types: [exile_creature]〔第266弾の
型印〕＋ chooser: opp。追加語彙・
エンジン変更なし）。

ラウンド524で登録済み（新規登録1件・
alias 畳み込み0件・差し戻し0・stale 0。
converted 10,510→10,511 / rejects
1,794→1,793、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
exile_filter は完全解消。本ラウンドで
再開バッチの新規登録が累計50件
（10,461→10,511）に達した。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の
作法）。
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
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot490 import FORMS, _build, _defns, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "exile_filter"
TARGETS = {"dmd13-003": (FORMS["dmd13-003"], "T1341",
                         "d13.jsonl")}
ALIASES = {"dmd13-003": []}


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
        assert ((a.get("source") or {}).get("aliases") or []) == \
            ALIASES.get(tid)


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == ALIASES[tid]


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
                  "mana", "text", "keywords", "abilities"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_yoru_moves_non_exile_to_mana(rules):
    """登録済みヨルムンガルド: 出た時、
    自分と相手の非エグザイル２体ずつが
    マナゾーンに置かれ、エグザイル
    T1340 は両陣営とも場に残る。"""
    e = _build(rules,
               {"hand": ["dmd13-003"],
                "bz": ["T001", "T005", "T1340"],
                "mana": ["T001"] * 8},
               {"bz": ["T001", "T008", "T1340"],
                "mana": ["T001"] * 2,
                "deck": ["T001"] * 15})
    mana0 = len(e.zlist("mana", 0))
    mana1 = len(e.zlist("mana", 1))
    _drive(e, play="dmd13-003",
           stop=lambda e: len(e.zlist("mana", 0)) >= mana0 + 2
           and len(e.zlist("mana", 1)) >= mana1 + 2)
    assert len(e.zlist("mana", 0)) == mana0 + 2
    assert len(e.zlist("mana", 1)) == mana1 + 2
    assert "T1340" in _defns(e, "bz", 0)
    assert "T1340" in _defns(e, "bz", 1)
