"""語彙パイロット第491弾（cards 側）:
ultra_dorongo（ウルトラ・ドロン・ゴー、
pure 2件全件）— 対象:
- dmr12-026 豚乱舞 ブータン・ジャクソン
  （proto T1342 型、alias dmr12-026m）
- dmr12-s03 凶槍乱舞 デスメタル・パンク
  （proto T1343 型、alias 無し）

形は tests/test_vocab_pilot491.py の
FORM 群参照（ドリフト: 第266弾の
ウルトラ・ドロン・ゴー確立形＋制限の
常在型5件。追加語彙・エンジン変更なし）。

ラウンド525で登録済み（新規登録2件・
alias 畳み込み0件・差し戻し0・stale 0。
converted 10,511→10,513 / rejects
1,793→1,791、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
ultra_dorongo は完全解消。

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
from tests.test_vocab_pilot491 import FORMS, _build, _defns, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "ultra_dorongo"
TARGETS = {"dmr12-026": (FORMS["dmr12-026"], "T1342",
                         "r12.jsonl"),
           "dmr12-s03": (FORMS["dmr12-s03"], "T1343",
                         "r12.jsonl")}
ALIASES = {"dmr12-026": ["dmr12-026m"],
           "dmr12-s03": []}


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


def test_registered_jackson_attack_minus3000(rules):
    """登録済みジャクソン: 攻撃する時、
    相手のクリーチャー１体のパワーは
    -3000される（T005 は破壊）。"""
    e = _build(rules,
               {"bz": ["dmr12-026"], "deck": ["T001"] * 10},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    _drive(e, atk="dmr12-026",
           stop=lambda e: "T005" in _defns(e, "graveyard", 1))
    assert "T005" in _defns(e, "graveyard", 1)


def test_registered_death_ultra_dorongo(rules):
    """登録済みデスメタル・パンク:
    破壊されて離れた時、手札の《乱舞》名
    エグザイル T1344 を場に出す。"""
    e = _build(rules,
               {"bz": ["dmr12-s03"], "hand": ["T1344"],
                "deck": ["T001"] * 10},
               {"hand": ["T056"], "mana": ["T008"] * 3,
                "deck": ["T001"] * 15})
    _drive(e, play="T056",
           stop=lambda e: "T1344" in _defns(e, "bz", 0))
    assert "dmr12-s03" in _defns(e, "graveyard", 0)
    assert "T1344" in _defns(e, "bz", 0)
