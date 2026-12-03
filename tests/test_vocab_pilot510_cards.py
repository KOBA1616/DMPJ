"""語彙パイロット第510弾（cards 側）:
once_per_turn_free_summon_permission（各ターンに
一度の無料召喚の許可、pure 2件全件）—
allow 項目への free の追加（defs / schema /
エンジン）。
— 対象:
- dmex15-b040 大集結！アクア・ブラザーズ
  （proto T1379 型、alias dmx25-001）
- dm26ex3-023 砕慄接続 グレイトフル・ベン
  （proto T1380 型、alias 7件）

形は tests/test_vocab_pilot510.py の FORM
参照（allow の free は本弾で追加。true は
無条件、辞書はフィルタ。アクアの条件は
常在型の if、ベンの無料化は
free {race_has: ディスタス}）。

ラウンド544で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,545→10,547 /
rejects 1,755→1,753）。
once_per_turn_free_summon_permission は
完全解消。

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
from tests.test_vocab_pilot510 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _main_decision, _opts, _play_key,
    _tapped_mana)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "once_per_turn_free_summon_permission"
AQUA = "dmex15-b040"
BEN = "dm26ex3-023"
ALIASES = {AQUA: ["dmx25-001"],
           BEN: ["dm22rp1-sp3", "dm23bd1-be004", "dm23bd1-se005",
                 "dm25rp1-td02", "dmart09-003", "dmex19-s20",
                 "dmrp18-s09"]}
OFFICIAL_FILE = {AQUA: "ex15.jsonl", BEN: "26ex3.jsonl"}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_family_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
    for tid, form in FORMS.items():
        a = find(CONVERTED, tid)
        assert a is not None
        assert {k: v for k, v in a.items() if k != "source"} == \
            {"id": tid, **{k: v for k, v in form.items()
                           if k != "id"}}
        assert not (a.get("source") or {}).get("unsupported")
        assert ((a.get("source") or {}).get("aliases") or []) == \
            ALIASES[tid]


def test_identity_not_stale():
    for tid, als in ALIASES.items():
        assert canon_id(tid) == tid
        assert aliases_for(FORMS[tid]["name"], tid) == als
        for al in als:
            assert canon_id(al) == tid


def test_not_registered_anywhere_else():
    for tid in (*FORMS, *[al for als in ALIASES.values()
                          for al in als]):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, form in FORMS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities", "keywords"):
            if k in form:
                assert proto[k] == form[k], k
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]


def test_official_row_consistency():
    for tid, form in FORMS.items():
        off = _official(tid, OFFICIAL_FILE[tid])
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert off["text"] == form["text"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_aqua_free_summon(rules):
    """登録済みアクア・ブラザーズ: 手札7枚以上で
    リキッド・ピープル（T384）を無料で召喚できる。"""
    e = _build(rules,
               {"bz": [AQUA],
                "hand": ["T384"] + ["T001"] * 7,
                "mana": ["T010", "T005", "T005"]},
               {"deck": ["T001"] * 15})
    d = _main_decision(e)
    keys = [o["key"] for o in d["options"]]
    assert "play:T384:free" in keys
    _play_key(e, d, "play:T384:free", "T384")
    assert _tapped_mana(e) == 0


def test_registered_ben_distas_free(rules):
    """登録済みグレイトフル・ベン: マナゾーンの
    ディスタス（T1098）を無料で召喚できる。"""
    e = _build(rules,
               {"bz": [BEN],
                "mana": ["T1098", "T1303", "T001", "T001",
                         "T005", "T010"]},
               {"deck": ["T001"] * 15})
    d = _main_decision(e)
    opts = _opts(d)
    assert opts["play:T1098:msum"].get("free") is True
    assert not opts["play:T001:msum"].get("free")
    _play_key(e, d, "play:T1098:msum", "T1098")
    assert _tapped_mana(e) == 0
