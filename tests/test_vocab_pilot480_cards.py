"""語彙パイロット第480弾（cards 側）:
per_civilization_selection（pure 3件全件）— 対象:
- dm26ex2-mc007 天罪堕将 アルカクラウン
  （proto T1312 型、alias dmbd01-003）
- dm26ex3-014 邪帝類五龍目 ドミティウス
  （proto T1313 型、alias dmex16-032 / dmr14-s05 /
  promoy15-062）
- dm25ex3-td10 ジョー！ジョー！友ジョー！
  （proto T1314 型、alias dmex15-b011）

形は tests/test_vocab_pilot480.py の FORM 群
参照（ドリフト: 文明ごとの if {exists} ＋
may [play_free] への分解。追加語彙・エンジン
変更なし）。

ラウンド514で登録済み（新規登録3件・alias
畳み込み0件〔alias は独立行が無く、source.aliases
に自動付与〕・差し戻し0・stale 0。converted
10,485→10,488 / rejects 1,819→1,816、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
per_civilization_selection は完全解消。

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
from tests.test_vocab_pilot480 import (  # noqa: E402
    FORM_CROWN, FORM_DOMITIUS, FORM_YUJO, _defns, _drive)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "per_civilization_selection"
TARGETS = {"dm26ex2-mc007": (FORM_CROWN, "T1312", "26ex2.jsonl"),
           "dm26ex3-014": (FORM_DOMITIUS, "T1313", "26ex3.jsonl"),
           "dm25ex3-td10": (FORM_YUJO, "T1314", "25ex3.jsonl")}
ALIASES = {"dm26ex2-mc007": ["dmbd01-003"],
           "dm26ex3-014": ["dmex16-032", "dmr14-s05",
                           "promoy15-062"],
           "dm25ex3-td10": ["dmex15-b011"]}
ALL_ALIASES = [a for v in ALIASES.values() for a in v]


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
        assert aliases_for(form["name"], tid) == ALIASES.get(tid, [])
        for a in ALIASES.get(tid, []):
            assert a not in {r["id"] for r in _reject_rows()}
            assert canon_id(a) == tid


def test_not_registered_anywhere_else():
    for tid in list(TARGETS) + ALL_ALIASES:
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


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def test_pilot480_crown_registered_behavior(rules):
    """登録済みアルカクラウン: 山札上５枚から
    各文明のクリーチャーを１体ずつ出し、残りの
    呪文は山札の一番下へ。"""
    e = _build(rules,
               {"hand": ["dm26ex2-mc007"],
                "mana": ["T211", "T008"] + ["T001"] * 7,
                "deck": ["T339", "T127", "T329", "T001", "T523"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dm26ex2-mc007",
           stop=lambda e: "T523" in _defns(e, "deck", 0)
           and len(_defns(e, "bz", 0)) >= 5)
    bz = _defns(e, "bz", 0)
    for dn in ("dm26ex2-mc007", "T339", "T127", "T329", "T001"):
        assert dn in bz, dn
    assert _defns(e, "deck", 0)[-1] == "T523"
