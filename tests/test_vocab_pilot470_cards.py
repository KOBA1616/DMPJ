"""語彙パイロット第470弾（cards 側）: cast_from_mana
（pure 2件）— 対象:
- dm25ex3-rp4s11 究極の魔誕（闇/火/自然 / コスト5 /
  呪文、keywords [g_strike]、mana_cast: true）
- dmrp11-s12 生命と大地と轟破の決断（自然 /
  コスト5 / 呪文、mana_cast: true +
  mana_cast_bottom: true、modal 2回選択）

形は tests/test_vocab_pilot470.py の FORM_A /
FORM_B 参照（新語彙 mana_cast / mana_cast_bottom、
第226弾 grave_cast の姉妹。エンジン・defs・
スキーマ変更あり）。

ラウンド504で登録済み（新規登録2件・差し戻し0・
alias 畳み込み0・stale 0。converted 10,463→10,465 /
rejects 1,842→1,840、登録形は提出形と完全一致
〔source 以外の全フィールド〕、source.aliases に
dm25ex3-rp4s11 は4件・dmrp11-s12 は [dmart04-002]
が自動付与）。pure の cast_from_mana は完全解消
（multi 行 dmrp21-025 に cip_reuse と組で残る）。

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
from tests.test_vocab_pilot470 import FORM_A, FORM_B  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "cast_from_mana"
TARGETS = {"dm25ex3-rp4s11": (FORM_A, "T1292", "25ex3.jsonl"),
           "dmrp11-s12": (FORM_B, "T1293", "rp11.jsonl")}
ALIASES = {"dm25ex3-rp4s11": ["dm25ex3-rp4sec12",
                              "dm25rp4-chosec07",
                              "dm25rp4-s11", "dm25rp4-sec12"],
           "dmrp11-s12": ["dmart04-002"]}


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
        assert a["text"] == form["text"]  # 公式全文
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
        assert d.mana_cast is True
        assert d.spell == form["spell"]
        proto = proto_card(tno)
        for k in ("name", "types", "civs", "cost", "mana",
                  "text", "spell"):
            assert proto[k] == form[k], (tid, k)
        assert proto.get("keywords") == form.get("keywords")
        assert proto.get("mana_cast") is True
        assert proto.get("mana_cast_bottom") == \
            form.get("mana_cast_bottom")


def test_official_row_consistency():
    for tid, (form, _t, pf) in TARGETS.items():
        off = _official(tid, pf)
        assert off["name"] == form["name"]
        assert off["text"].rstrip("\n") == form["text"]
        assert int(off["cost"]) == form["cost"]
        assert int(off["mana"]) == form["mana"]
        assert off["card_type"] == "呪文"
