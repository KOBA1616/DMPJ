"""語彙パイロット第476弾（cards 側）:
cost_reduce_per_element（pure 2件のうち
正本1件＋alias 1件）— 対象:
- dm26ex4-007 切札電融 ”銃銃銃“ジョランド
  （alias dm26ex4-sec017）

形は tests/test_vocab_pilot476.py の FORM 参照
（ドリフト: 「自分のエレメント１つにつき」は
count {zone: bz, owner: you} のフィルタ無し形で
数えられ、登録済み dm26rp1-075 がフィルタ付き
形を登録済み。追加語彙・エンジン変更なし）。

ラウンド510で登録済み（新規登録1件＋alias
畳み込み1件・差し戻し0・stale 0。converted
10,474→10,475 / rejects 1,831→1,829、登録形は
提出形と完全一致〔source 以外の全フィールド〕、
alias dm26ex4-sec017 が source.aliases に
自動付与）。cost_reduce_per_element は完全解消。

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
from tests.test_vocab_pilot476 import FORM, _norm  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "cost_reduce_per_element"
TARGETS = {"dm26ex4-007": (FORM, "T1304", "26ex4.jsonl")}
ALIASES = {"dm26ex4-007": ["dm26ex4-sec017"]}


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
        assert (a.get("source") or {}).get("aliases") == ALIASES[tid]


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == ALIASES[tid]
        for a in ALIASES[tid]:
            assert a not in {r["id"] for r in _reject_rows()}
            assert canon_id(a) == tid


def test_not_registered_anywhere_else():
    for tid in list(TARGETS) + ALIASES["dm26ex4-007"]:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert d.abilities[-3:] == _norm(FORM["abilities"])
    proto = proto_card("T1304")
    assert proto["name"] == FORM["name"]
    for k in ("types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "abilities"):
        assert proto[k] == FORM[k], k


def test_official_row_consistency():
    off = _official("dm26ex4-007", "26ex4.jsonl")
    assert off["name"] == FORM["name"]
    assert int(off["cost"]) == FORM["cost"]
    assert int(off["power"]) == FORM["power"]
    assert off["text"] == FORM["text"]
    assert off["race"].split("/") == FORM["races"]
