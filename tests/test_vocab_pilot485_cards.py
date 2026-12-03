"""語彙パイロット第485弾（cards 側）:
opponent_selects_shield（自分のシールドを
相手に選ばせる、pure 2件全件）— 対象:
- dm30-018 森獣妖精ポニーネイチャー
  （proto T1328 型、alias dm30-018hc）
- dm31-044 貴星虫イザハヤテ
  （proto T1329 型、alias dm31-044hc）

形は tests/test_vocab_pilot485.py の FORM 群
参照（ドリフト: choose {select: {zone:
shield, owner: you, chooser: opp, count: 1},
as: pick}〔登録済み dm23ex3-tr06 の先例〕
＋if {exists: {ref: pick, ...}} の振り分け。
追加語彙・エンジン変更なし）。

ラウンド519で登録済み（新規登録2件・alias
畳み込み0件〔hc は source.aliases に記録、
別行なし〕・差し戻し0・stale 0。converted
10,500→10,502 / rejects 1,804→1,802、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
opponent_selects_shield は完全解消。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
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
from tests.test_vocab_pilot485 import (  # noqa: E402
    FORMS, _build, _defns, _play_and_resolve)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "opponent_selects_shield"
TARGETS = {"dm30-018": (FORMS["dm30-018"], "T1328",
                        "30.jsonl"),
           "dm31-044": (FORMS["dm31-044"], "T1329",
                        "31.jsonl")}
ALIASES = {"dm30-018": ["dm30-018hc"],
           "dm31-044": ["dm31-044hc"]}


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


def test_registered_pony_creature_from_shield(rules):
    """登録済みポニー: 出た時、相手が選んだ
    シールドの T005 を場に出す。"""
    e = _build(rules,
               {"hand": ["dm30-018"], "mana": ["T001"] * 7,
                "shield": ["T005", "T006"]},
               {"deck": ["T001"] * 15})
    picked = _play_and_resolve(
        e, "play:dm30-018", "T005",
        stop=lambda e: "T005" in _defns(e, "bz", 0))
    assert picked["done"]
    assert "T005" in _defns(e, "bz", 0)
    assert "dm30-018" in _defns(e, "bz", 0)


def test_registered_hayate_samurai_from_shield(rules):
    """登録済みイザハヤテ: 自分のサムライ
    （T655）が破壊された時、相手が選んだ
    シールドの T930 を場に出す。"""
    e = _build(rules,
               {"bz": ["dm31-044", "T655"],
                "shield": ["T930", "T006"],
                "deck": ["T001"] * 15},
               {"hand": ["T056"], "mana": ["T008"] * 3,
                "deck": ["T001"] * 15})
    picked = _play_and_resolve(
        e, "play:T056", "T930",
        stop=lambda e: "T930" in _defns(e, "bz", 0),
        target_defn="T655")
    assert "T655" in _defns(e, "graveyard", 0)
    assert picked["done"]
    assert "T930" in _defns(e, "bz", 0)
