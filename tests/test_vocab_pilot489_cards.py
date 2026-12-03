"""語彙パイロット第489弾（cards 側）:
exile_category_restriction（自分の他の
《X》名エグザイルを出すことはできない、
pure 2件全件）— 対象:
- dm22ex2-036 制服槍 ブータン
  （proto T1338 型、alias dm22ex2-12a /
  dm22ex2-12b）
- dmr11-s03 翔帆轟音 グローバ・ライズ
  （proto T1339 型、alias 無し）

形は tests/test_vocab_pilot489.py の
FORM 群参照（ドリフト: 第266弾・
第481弾の制限の常在型5件〔deny
enter_bz〕。追加語彙・エンジン変更
なし）。

ラウンド523で登録済み（新規登録2件・
alias 畳み込み0件・差し戻し0・stale 0。
converted 10,508→10,510 / rejects
1,796→1,794、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
exile_category_restriction は完全解消。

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
from tests.test_vocab_pilot489 import FORMS, _build, _defns, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "exile_category_restriction"
TARGETS = {"dm22ex2-036": (FORMS["dm22ex2-036"], "T1338",
                           "22ex2.jsonl"),
           "dmr11-s03": (FORMS["dmr11-s03"], "T1339",
                         "r11.jsonl")}
ALIASES = {"dm22ex2-036": ["dm22ex2-12a", "dm22ex2-12b"],
           "dmr11-s03": []}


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
                  "mana", "text", "keywords", "abilities",
                  "evolve_from"):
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


def test_registered_butan_cip_destroys(rules):
    """登録済みブータン: 出た時、自分の
    クリーチャー２体と相手の１体が破壊
    される。"""
    e = _build(rules,
               {"hand": ["dm22ex2-036"], "bz": ["T001", "T005"],
                "mana": ["T008", "T001"]},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive(e, play="dm22ex2-036",
           stop=lambda e: len(_defns(e, "graveyard", 0)) >= 2
           and len(_defns(e, "graveyard", 1)) >= 1)
    assert len(_defns(e, "graveyard", 0)) == 2
    assert len(_defns(e, "graveyard", 1)) == 1


def test_registered_globa_power_boost(rules):
    """登録済みグローバ・ライズ: 自分の他の
    クリーチャーはパワー+3000。"""
    e = _build(rules,
               {"bz": ["dmr11-s03", "T001"],
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T001")
    assert e.chars_ro(cid).get("power") == 5000
