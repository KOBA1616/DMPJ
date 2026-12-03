"""語彙パイロット第487弾（cards 側）:
name_or_filter（名前の OR フィルタ、
pure 2件全件）— 対象:
- dmex08-225 東京ミステリーサーカスからの
  挑戦状（proto T1332 型、alias 無し）
- dmex08-229 出前百丁 チャル名人
  （proto T1333 型、alias dmrp05-001）

形は tests/test_vocab_pilot487.py の
FORM 群参照（ドリフト: filter の any_of
に name_has を並べる確立形＋山札サーチ
choose {look: true, count: all,
up_to: true} の確立形。追加語彙・
エンジン変更なし）。

ラウンド521で登録済み（新規登録2件・
alias 畳み込み0件〔dmrp05-001 は
source.aliases に記録、別行なし〕・
差し戻し0・stale 0。converted
10,504→10,506 / rejects 1,800→1,798、
登録形は提出形と完全一致〔source 以外の
全フィールド〕）。name_or_filter は
完全解消。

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
from tests.test_vocab_pilot487 import FORMS, _build, _defns, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "name_or_filter"
TARGETS = {"dmex08-225": (FORMS["dmex08-225"], "T1332",
                          "ex08.jsonl"),
           "dmex08-229": (FORMS["dmex08-229"], "T1333",
                          "ex08.jsonl")}
ALIASES = {"dmex08-225": [],
           "dmex08-229": ["dmrp05-001"]}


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
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]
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


def test_registered_chosenjo_plays_creature_free(rules):
    """登録済み挑戦状: 手札の《ミステリー》名
    T401 をコストを支払わずに召喚する。"""
    e = _build(rules,
               {"hand": ["dmex08-225", "T401", "T001"],
                "mana": ["T001"] * 5,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    _drive(e, play="dmex08-225", pick_defn="T401",
           stop=lambda e: "T401" in _defns(e, "bz", 0))
    assert "T401" in _defns(e, "bz", 0)
    assert "T001" in _defns(e, "hand", 0)


def test_registered_charu_puts_all_kan(rules):
    """登録済みチャル名人: 山札2枚＋手札1枚の
    《漢》名 T1334 をすべて場に出す。"""
    e = _build(rules,
               {"hand": ["dmex08-229", "T1334"],
                "mana": ["T001"] * 9,
                "deck": ["T1334", "T001", "T1334"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dmex08-229", pick_defn="T1334",
           stop=lambda e: _defns(e, "bz", 0).count("T1334") >= 3)
    assert _defns(e, "bz", 0).count("T1334") == 3
    assert "T1334" not in _defns(e, "deck", 0)
