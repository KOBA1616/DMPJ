"""語彙パイロット第474弾（cards 側）:
played_free_trigger（pure 2件）— 対象:
- dmbd01-001 闇鎧亜キング・アルカディアス
- dmbd21-012 D２V３ 終断のデッドトロン /
  デッドリー・ビッグバン

形は tests/test_vocab_pilot474.py の FORM_A /
FORM_B 参照（ドリフト: 「コストを支払わずに
出た時」は when の unpaid 照合〔第257弾〕で、
登録済み dm26ex2-022 が同一文面を登録済み。
追加語彙・エンジン変更なし）。

ラウンド508で登録済み（新規登録2件・差し戻し0・
alias 畳み込み0・stale 0。converted
10,470→10,472 / rejects 1,835→1,833、登録形は
提出形と完全一致〔source 以外の全フィールド〕、
aliases は両件とも無し）。
played_free_trigger は完全解消。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う
（第319弾以降の作法）。
"""
import copy
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot474 import FORM_A, FORM_B, _norm  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "played_free_trigger"
TARGETS = {"dmbd01-001": (FORM_A, "T1300", "bd01.jsonl"),
           "dmbd21-012": (FORM_B, "T1301", "bd21.jsonl")}
ALIASES = {"dmbd01-001": [], "dmbd21-012": []}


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
        assert (a.get("source") or {}).get("aliases") in (None, [])


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == []
        for a in ALIASES[tid]:
            assert a not in {r["id"] for r in _reject_rows()}


def test_not_registered_anywhere_else():
    for tid in list(TARGETS):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(FORM_A), TABLES)
    assert d.abilities[-2:] == _norm(FORM_A["abilities"])
    proto = proto_card("T1300")
    assert proto["name"] == FORM_A["name"]
    for k in ("types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "evolve_from",
              "abilities"):
        assert proto[k] == FORM_A[k], k
    d = parse_card(copy.deepcopy(FORM_B), TABLES)
    assert d.faces[0].abilities[1:] == \
        _norm(FORM_B["faces"][0]["abilities"])
    assert d.faces[1].spell == FORM_B["faces"][1]["spell"]
    proto = proto_card("T1301")
    assert proto["name"] == FORM_B["name"]
    assert proto["faces"] == FORM_B["faces"]


def test_official_row_consistency():
    off = _official("dmbd01-001", "bd01.jsonl")
    assert off["name"] == FORM_A["name"]
    assert int(off["cost"]) == FORM_A["cost"]
    assert int(off["power"]) == FORM_A["power"]
    assert off["text"] == FORM_A["text"]
    assert off["race"].split("/") == FORM_A["races"]
    off = _official("dmbd21-012", "bd21.jsonl")
    assert off["name"] == FORM_B["name"]
    for i in (0, 1):
        assert off["faces"][i]["name"] == \
            FORM_B["faces"][i]["name"]
        assert off["faces"][i]["text"] == \
            FORM_B["faces"][i]["text"]
        assert int(off["faces"][i]["cost"]) == \
            FORM_B["faces"][i]["cost"]
