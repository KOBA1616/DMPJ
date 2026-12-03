"""語彙パイロット第472弾（cards 側）:
rinfinity（pure 2件）— 対象:
- dm22rp2x-sp2 天地命動 バラギアラ / 輪廻暴聖
- dm23ex2-003 天地命動 バラギアラ / 輪廻暴氷

形は tests/test_vocab_pilot472.py の FORM_A /
FORM_B 参照（ドリフト: 第267弾の確立形 rinne。
クリーチャー面は登録済み dm26rp3-s011 の登録形
と同一、呪文面は既存語彙のみ。追加語彙・
エンジン変更なし）。

ラウンド506で登録済み（新規登録2件・差し戻し0・
alias 畳み込み0・stale 0。converted 10,466→10,468 /
rejects 1,839→1,837、登録形は提出形と完全一致
〔source 以外の全フィールド〕、source.aliases に
dm22rp2x-sp2 は [dm22rp2-sp2, dmrp08-mh01]・
dm23ex2-003 は [dmrp08-mh02] が自動付与）。
rinfinity は完全解消。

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
from tests.test_vocab_pilot472 import FORM_A, FORM_B  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "rinfinity"
TARGETS = {"dm22rp2x-sp2": (FORM_A, "T1296", "22rp2x.jsonl"),
           "dm23ex2-003": (FORM_B, "T1297", "23ex2.jsonl")}
ALIASES = {"dm22rp2x-sp2": ["dm22rp2-sp2", "dmrp08-mh01"],
           "dm23ex2-003": ["dmrp08-mh02"]}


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
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.faces[0].rinne is True
        assert d.faces[1].spell == form["faces"][1]["spell"]
        proto = proto_card(tno)
        assert proto["name"] == form["name"]
        assert proto["faces"] == form["faces"]


def test_official_row_consistency():
    for tid, (form, _t, pf) in TARGETS.items():
        off = _official(tid, pf)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["faces"][0]["cost"]
        assert int(off["power"]) == form["faces"][0]["power"]
        for i in (0, 1):
            assert off["faces"][i]["name"] == \
                form["faces"][i]["name"]
            assert off["faces"][i]["text"].rstrip("\n") == \
                form["faces"][i]["text"]
            assert int(off["faces"][i]["cost"]) == \
                form["faces"][i]["cost"]
