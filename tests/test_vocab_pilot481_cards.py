"""語彙パイロット第481弾（cards 側）:
doron_go（pure 3件全件）— 対象:
- dm22ex1-071 神豚 ブータンPOP
  （proto T1315 型、alias dmr11-020 /
  dmr11-020m / dmx25-035 / promoy12-053）
- dm24ex3-rp2tr05 灼熱連鎖 テスタ・ロッサ
  （proto T1316 型、alias dm24rp2-tr05 /
  dmex16-008 / dmr11-s05）
- dm26rp2-td001 神聖牙 UK パンク
  （proto T1317 型、alias dmr11-v01）

形は tests/test_vocab_pilot481.py の FORM 群
参照（ドリフト: 第266弾の確立形＝破壊時誘発
move {reason: put} ＋ 制限の常在型5件
〔deny enter_bz〕。追加語彙・エンジン変更なし）。

ラウンド515で登録済み（新規登録3件・alias
畳み込み0件〔alias は独立行が無く、source.aliases
に自動付与〕・差し戻し0・stale 0。converted
10,488→10,491 / rejects 1,816→1,813、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
doron_go は完全解消。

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
from tests.test_vocab_pilot481 import (  # noqa: E402
    FORMS, PROTO_OF, _defns, _drive)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "doron_go"
TARGETS = {"dm22ex1-071": (FORMS["dm22ex1-071"], "T1315",
                           "22ex1.jsonl"),
           "dm24ex3-rp2tr05": (FORMS["dm24ex3-rp2tr05"], "T1316",
                               "24ex3.jsonl"),
           "dm26rp2-td001": (FORMS["dm26rp2-td001"], "T1317",
                             "26rp2.jsonl")}
ALIASES = {"dm22ex1-071": ["dmr11-020", "dmr11-020m", "dmx25-035",
                           "promoy12-053"],
           "dm24ex3-rp2tr05": ["dm24rp2-tr05", "dmex16-008",
                               "dmr11-s05"],
           "dm26rp2-td001": ["dmr11-v01"]}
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


def test_registered_butan_doron_go(rules):
    """登録済みブータンPOP: 破壊されると手札の
    2枚目がドロン・ゴーで出る。"""
    e = _build(rules,
               {"bz": ["dm22ex1-071"], "hand": ["dm22ex1-071"]},
               {"hand": ["T056"], "mana": ["T008"] * 3})
    _drive(e, play="T056",
           stop=lambda e: _defns(e, "bz", 0).count("dm22ex1-071") == 1
           and "dm22ex1-071" in _defns(e, "graveyard", 0))
    assert "dm22ex1-071" in _defns(e, "graveyard", 0)
    assert _defns(e, "bz", 0).count("dm22ex1-071") == 1


def test_registered_uk_summon_cip(rules):
    """登録済み UK パンク: 召喚して出た時、
    墓地のコスト７以下の3種族をすべて出す。"""
    e = _build(rules,
               {"hand": ["dm26rp2-td001"], "mana": ["T001"] * 11,
                "graveyard": ["T1186", "T915", "T687", "T1034",
                              "T001"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dm26rp2-td001",
           stop=lambda e: "T687" in _defns(e, "bz", 0))
    bz = _defns(e, "bz", 0)
    for dn in ("dm26rp2-td001", "T1186", "T915", "T687"):
        assert dn in bz, dn
    grave = _defns(e, "graveyard", 0)
    assert "T1034" in grave and "T001" in grave
