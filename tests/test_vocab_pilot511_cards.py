"""語彙パイロット第511弾（cards 側）:
kirifudash_revo（キリフダReVo、pure 2件の
うち1件）— via への kirifudash の追加
（defs / schema）。
— 対象:
- dmrp16-020 スパダチ モンキッドR
  （proto T1381 型、alias promoy19-067）を登録
- dmrp16-011 スパダチ ケントナークR は
  差し戻し（出場の置換が未実装のため。
  rejects の行は元の行のまま残っている）

形は tests/test_vocab_pilot511.py の FORM
参照（キリフダッシュの play_self に
via: kirifudash、キリフダReVo は when の
via 照合）。

ラウンド545で登録（新規登録1件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し1件。converted 10,547→10,548 /
rejects 1,753→1,752）。
kirifudash_revo は残り1件（ケントナークR）。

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
from tests.test_vocab_pilot511 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _bz_defns, _drive_attack,
    _zone_defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "kirifudash_revo"
MONKID = "dmrp16-020"
KENTNARK = "dmrp16-011"
ALIASES = {MONKID: ["promoy19-067"]}
OFFICIAL_FILE = {MONKID: "rp16.jsonl"}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_family_partially_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == [KENTNARK]   # ケントナークR は差し戻しで残る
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
                          for al in als], KENTNARK):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None
    assert find(CONVERTED, KENTNARK) is None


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


def test_registered_monkid_revo(rules):
    """登録済みモンキッドR: キリフダッシュで
    出たら、キリフダReVo で相手のクリーチャー
    すべてが持ち主のマナゾーンに置かれる。"""
    e = _build(rules,
               {"bz": ["T005"], "hand": [MONKID],
                "mana": ["T001"] * 10},
               {"bz": ["T008", "T001"], "deck": ["T001"] * 15})
    seen = _drive_attack(e, "attack:T005:player")
    assert seen
    assert MONKID in _bz_defns(e, 0)
    assert _bz_defns(e, 1) == []
    p1_mana = _zone_defns(e, "mana", 1)
    assert "T008" in p1_mana and "T001" in p1_mana
