"""語彙パイロット第475弾（cards 側）:
once_per_turn_graveyard_summon_permission
（pure 2件）— 対象:
- dm23bd1-011 覇王 スカール-1
- dm23bd1-012 妖精 ミンメイ-1

形は tests/test_vocab_pilot475.py の FORM_A /
FORM_B 参照（ドリフト: ターン1回の召喚許可は
allow 項目の once: true で表せ、登録済み
dm26rp3-040 / dmrp17-026 が同一文面を登録済み。
追加語彙・エンジン変更なし）。登録形は提出形と
abilities の順序のみ異なる（submit が partial の
順序〔sac_reduce → allow〕に整列させる）。

ラウンド509で登録済み（新規登録2件・差し戻し0・
alias 畳み込み0・stale 0。converted
10,472→10,474 / rejects 1,833→1,831、alias は
dm23bd1-011 に dm23bd1-be008、dm23bd1-012 に
dm23bd1-be009 が source.aliases に自動付与）。
once_per_turn_graveyard_summon_permission は
完全解消。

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
from tests.test_vocab_pilot475 import ALLOW_A, ALLOW_B, FORM_A, FORM_B, SAC  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "once_per_turn_graveyard_summon_permission"
TARGETS = {"dm23bd1-011": (FORM_A, "T1302", "23bd1.jsonl"),
           "dm23bd1-012": (FORM_B, "T1303", "23bd1.jsonl")}
ALIASES = {"dm23bd1-011": ["dm23bd1-be008"],
           "dm23bd1-012": ["dm23bd1-be009"]}
REG_ABILITIES = {"dm23bd1-011": [SAC, ALLOW_A],
                 "dm23bd1-012": [SAC, ALLOW_B]}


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
        exp = {"id": tid,
               **{k: v for k, v in form.items() if k != "id"}}
        exp["abilities"] = REG_ABILITIES[tid]  # 登録形の順序
        assert {k: v for k, v in a.items() if k != "source"} == exp
        assert not (a.get("source") or {}).get("unsupported")
        assert (a.get("source") or {}).get("aliases") == ALIASES[tid]


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == ALIASES[tid]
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
    for tid, (form, t, _f) in TARGETS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-2:] == form["abilities"]
        proto = proto_card(t)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]
