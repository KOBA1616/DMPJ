"""語彙パイロット第509弾（cards 側）:
shield_force_filter（「シールド・フォース」
能力を持つクリーチャーを filter で絞る、
pure 2件全件）— filter キー sforce の追加
（defs / schema / エンジン / Rust）。
— 対象:
- dm28-021 フォース・オペレーション
  （proto T1377 型、alias 無し）
- dm30-025 フォース・リローデッド
  （proto T1378 型、alias 無し）

形は tests/test_vocab_pilot509.py の FORM
参照（filter sforce は本弾で追加、
draw の count 式は dm22rp2x-tf6 先例、
「出す」は move reason: put）。

ラウンド543で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,543→10,545 /
rejects 1,757→1,755）。
shield_force_filter は完全解消。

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
from tests.test_vocab_pilot509 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _bz_defns, _drive, _zone_defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "shield_force_filter"
FORCE_OP = "dm28-021"
FORCE_RELOADED = "dm30-025"
ALIASES = {FORCE_OP: [], FORCE_RELOADED: []}
OFFICIAL_FILE = {FORCE_OP: "28.jsonl",
                 FORCE_RELOADED: "30.jsonl"}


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
                  "mana", "text", "abilities", "spell",
                  "keywords"):
            if k in form:
                assert proto[k] == form[k], k
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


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


def test_registered_force_op_draws_per_sforce_creature(rules):
    """登録済みフォース・オペレーション:
    シールド・フォース持ち2体で2枚引く。"""
    e = _build(rules,
               {"hand": [FORCE_OP],
                "mana": ["T003", "T001", "T001"],
                "bz": ["T310", "T311", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    h0 = len(e.zlist("hand", 0))
    st = _drive(e, play=FORCE_OP,
                stop=lambda e: FORCE_OP in _zone_defns(e, "graveyard", 0))
    assert st.get("played")
    assert len(e.zlist("hand", 0)) == h0 + 1


def test_registered_force_reloaded_returns_and_puts_back(rules):
    """登録済みフォース・リローデッド: T310 を
    手札に戻し、その後出し直す。"""
    e = _build(rules,
               {"hand": [FORCE_RELOADED], "mana": ["T003"],
                "bz": ["T310", "T001"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play=FORCE_RELOADED,
                stop=lambda e: FORCE_RELOADED in _zone_defns(e, "graveyard", 0)
                and "T310" in _bz_defns(e, 0))
    assert st.get("played")
    assert "T310" in _bz_defns(e, 0)
    assert "T310" not in _zone_defns(e, "hand", 0)
    assert "T001" in _bz_defns(e, 0)
