"""語彙パイロット第479弾（cards 側）:
next_spell_cost_reduction（pure 3件全件）— 対象:
- dm29-046 魔光人形ドンキノフ
  （proto T1309 型、alias 無し）
- dm23rp2x-035 音愛楽団 ブリーチ（proto T1310 型、
  alias dm23rp2-035 は独立行なし）
- dmr01-080 スペル・セブ・パーロック（proto
  T1311 型、alias 無し）

形は tests/test_vocab_pilot479.py の FORM 群
参照（ドリフト: modify ＋ cost_may(once) の
確立形。追加語彙・エンジン変更なし）。

ラウンド513で登録済み（新規登録3件・alias
畳み込み0件・差し戻し0・stale 0。converted
10,482→10,485 / rejects 1,822→1,819、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
next_spell_cost_reduction は完全解消。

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
from tests.test_vocab_pilot479 import (  # noqa: E402
    FORM_BLEACH, FORM_DONKI, FORM_PARLOCK, _defns, _drive,
    _tapped_mana)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "next_spell_cost_reduction"
TARGETS = {"dm29-046": (FORM_DONKI, "T1309", "29.jsonl"),
           "dm23rp2x-035": (FORM_BLEACH, "T1310", "23rp2x.jsonl"),
           "dmr01-080": (FORM_PARLOCK, "T1311", "r01.jsonl")}
ALIASES = {"dm23rp2x-035": ["dm23rp2-035"]}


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
    for tid in list(TARGETS) + ["dm23rp2-035"]:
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
                  "mana", "text", "abilities"):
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


def test_pilot479_donki_registered_behavior(rules):
    """登録済みドンキノフ: 召喚すると、次に唱える
    呪文（T523・火コスト3）が下限1で唱えられる
    （タップするマナは召喚3＋詠唱1＝4枚）。"""
    e = _build(rules,
               {"hand": ["dm29-046", "T523"],
                "mana": ["T008", "T329", "T329", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="dm29-046", pay_pick="T001,T001,T008",
           stop=lambda e: "dm29-046" in _defns(e, "bz", 0))
    _drive(e, play="T523",
           stop=lambda e: "T523" in _defns(e, "graveyard", 0))
    assert "T523" in _defns(e, "graveyard", 0)
    assert _tapped_mana(e, 0) == 4   # 3＋1（下限1）
