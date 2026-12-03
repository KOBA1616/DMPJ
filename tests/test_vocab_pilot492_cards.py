"""語彙パイロット第492弾（cards 側）:
break_all_except（選んだ2つ以外の
シールドをすべてブレイクする、pure
2件全件）— 対象:
- dmr19-s07 音速 ソニックブーム
  （proto T1345 型、alias 無し）
- dm24ex3-rp3tr4 アイアン・マンハッタン
  （proto T1346 型、alias dm24rp3-tr04 /
  dmex19-s12 / dmrp05-s08 /
  promoy17-054）

形は tests/test_vocab_pilot492.py の
FORM 群参照（ドリフト: choose
{zone: shield, as: keep}＋第482弾の
exclude {ref: keep} で残数を数える
break。追加語彙・エンジン変更なし）。

ラウンド526で登録済み（新規登録2件・
alias 畳み込み0件・差し戻し0・stale 0。
converted 10,513→10,515 / rejects
1,791→1,789、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
break_all_except は完全解消。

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
from tests.test_vocab_pilot492 import FORMS, _build, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "break_all_except"
TARGETS = {"dmr19-s07": (FORMS["dmr19-s07"], "T1345",
                         "r19.jsonl"),
           "dm24ex3-rp3tr4": (FORMS["dm24ex3-rp3tr4"], "T1346",
                              "24ex3.jsonl")}
ALIASES = {"dmr19-s07": [],
           "dm24ex3-rp3tr4": ["dm24rp3-tr04", "dmex19-s12",
                              "dmrp05-s08", "promoy17-054"]}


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
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        proto = proto_card(tid_proto)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_sonic_breaks_all_but_two(rules):
    """登録済みソニックブーム: 出た時、
    相手のシールド5つのうち2つ以外が
    すべてブレイクされる。"""
    e = _build(rules,
               {"hand": ["dmr19-s07"], "mana": ["T005"] * 8,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    hand1 = len(e.zlist("hand", 1))
    _drive(e, play="dmr19-s07",
           stop=lambda e: len(e.zlist("shield", 1)) <= 2)
    assert len(e.zlist("shield", 1)) == 2
    assert len(e.zlist("hand", 1)) == hand1 + 3


def test_registered_manhattan_breaks_and_limits(rules):
    """登録済みマンハッタン: 出た時、
    相手のシールドは2つだけ残り、
    手札を1枚捨てると出場制限の保留が
    積まれる。"""
    e = _build(rules,
               {"hand": ["dm24ex3-rp3tr4", "T001"],
                "mana": ["T005"] * 9,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    _drive(e, play="dm24ex3-rp3tr4",
           stop=lambda e: len(e.zlist("shield", 1)) <= 2
           and len(e.s.enter_limits) >= 1)
    assert len(e.zlist("shield", 1)) == 2
    lim = e.s.enter_limits[-1]
    assert lim["player"] == 1 and lim["count"] == 1
