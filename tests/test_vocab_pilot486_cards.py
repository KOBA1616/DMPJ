"""語彙パイロット第486弾（cards 側）:
category_selection（山札の上から見て、
カテゴリごとに１枚ずつ手札に加える、
pure 2件全件）— 対象:
- dmx17-031 龍素遊戯（proto T1330 型）
- dmx22a-043 フォーチュン・スロット
  （proto T1331 型、alias dm31-043 /
  dmx14-070）

形は tests/test_vocab_pilot486.py の
FORM 群参照（ドリフト: カテゴリごとの
if {exists} ＋ may [move {to: hand}]
への分解〔第480弾と同型〕。追加語彙・
エンジン変更なし）。

ラウンド520で登録済み（新規登録2件・
alias 畳み込み0件〔dm31-043 / dmx14-070
は source.aliases に記録、別行なし〕・
差し戻し0・stale 0。converted
10,502→10,504 / rejects 1,802→1,800、
登録形は提出形と完全一致〔source 以外の
全フィールド〕）。category_selection は
完全解消。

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
from tests.test_vocab_pilot486 import FORMS, _build, _defns, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "category_selection"
TARGETS = {"dmx17-031": (FORMS["dmx17-031"], "T1330",
                         "x17.jsonl"),
           "dmx22a-043": (FORMS["dmx22a-043"], "T1331",
                          "x22.jsonl")}
ALIASES = {"dmx17-031": [],
           "dmx22a-043": ["dm31-043", "dmx14-070"]}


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
        assert d.spell == form["spell"]
        proto = proto_card(tid_proto)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities",
                  "spell"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert off["text"] == form["text"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_ryuso_all_categories(rules):
    """登録済み龍素遊戯: 山札上３枚（ドラゴン
    T329 / 非ドラゴン T001 / 呪文 T006）を
    それぞれ手札に加える。"""
    e = _build(rules,
               {"hand": ["dmx17-031"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T329", "T001", "T006"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dmx17-031",
           stop=lambda e: all(x in _defns(e, "hand", 0)
                              for x in ("T329", "T001", "T006")))
    hand = _defns(e, "hand", 0)
    for dn in ("T329", "T001", "T006"):
        assert dn in hand, dn


def test_registered_fortune_all_categories(rules):
    """登録済みフォーチュン・スロット: 山札上
    ４枚（T001 / T006 / T656 / T1020）を
    それぞれ手札に加える。"""
    e = _build(rules,
               {"hand": ["dmx22a-043"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T001", "T006", "T656", "T1020"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="dmx22a-043",
           stop=lambda e: all(x in _defns(e, "hand", 0)
                              for x in ("T006", "T656", "T1020")))
    hand = _defns(e, "hand", 0)
    for dn in ("T001", "T006", "T656", "T1020"):
        assert dn in hand, dn
