"""語彙パイロット第473弾（cards 側）:
enters_tapped_optional（pure 2件）— 対象:
- dm24bd5-029 爆転の妖精
- dm24ex1-083 開運うれぴーマネッキー

形は tests/test_vocab_pilot473.py の FORM_A /
FORM_B 参照（ドリフト: 「タップして出してもよい」
は第259弾の確立面項目 tap_entry、「可能ならこの
クリーチャーを攻撃する」は第51弾の must_be_attacked、
破壊→マナ置換は登録済み dmrp08-052 等の確立
replace 形。追加語彙・エンジン変更なし）。

ラウンド507で登録済み（新規登録2件・差し戻し0・
alias 畳み込み0・stale 0。converted 10,468→10,470 /
rejects 1,837→1,835、登録形は提出形と完全一致
〔source 以外の全フィールド〕、source.aliases に
dm24bd5-029 は [dm24ex3-039, dm24rp1-026]・
dm24ex1-083 は [dmrp16-083] が自動付与）。
enters_tapped_optional は完全解消。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う
（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot473 import FORM_A, FORM_B  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "enters_tapped_optional"
TARGETS = {"dm24bd5-029": (FORM_A, "T1298", "24bd5.jsonl"),
           "dm24ex1-083": (FORM_B, "T1299", "24ex1.jsonl")}
ALIASES = {"dm24bd5-029": ["dm24ex3-039", "dm24rp1-026"],
           "dm24ex1-083": ["dmrp16-083"]}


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
            ALIASES[tid]


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == ALIASES[tid]
        for a in ALIASES[tid]:
            assert a not in {r["id"] for r in _reject_rows()}


def test_not_registered_anywhere_else():
    for tid in list(TARGETS) + [a for v in ALIASES.values()
                                for a in v]:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, (form, tno, _f) in TARGETS.items():
        d = parse_card(__import__("copy").deepcopy(form), TABLES)
        assert d.tap_entry is True
        assert d.abilities[1:] == form["abilities"]
        proto = proto_card(tno)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "tap_entry",
                  "abilities"):
            assert proto[k] == form[k], (tno, k)


def test_official_row_consistency():
    for tid, (form, _t, pf) in TARGETS.items():
        off = _official(tid, pf)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]
