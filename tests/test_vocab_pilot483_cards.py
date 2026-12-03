"""語彙パイロット第483弾（cards 側）:
opponent_random_choice（pure 3件全件）— 対象:
- dmr01-004 ブルー・モヒート
  （proto T1322 型、alias 無し）
- dmr05-031 瞬速チョッパヤ・ドラゴン
  （proto T1323 型、alias 無し）
- dmr05-063 鬼奥義イッキウチ
  （proto T1324 型、alias 無し）

形は tests/test_vocab_pilot483.py の FORM 群
参照（ドリフト: select の chooser: opp
〔登録済み dm23rp3-065 の先例〕＋条件付き
S・トリガー付与〔dmx11-020 の先例〕＋
cost_of の式。追加語彙・エンジン変更なし）。

ラウンド517で登録済み（新規登録3件・alias
畳み込み0件・差し戻し0・stale 0。converted
10,494→10,497 / rejects 1,810→1,807、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
opponent_random_choice は完全解消。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので _conv_cache を直接使う
（第319弾以降の作法）。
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
from tests.test_vocab_pilot483 import (  # noqa: E402
    FORMS, _build, _defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "opponent_random_choice"
TARGETS = {"dmr01-004": (FORMS["dmr01-004"], "T1322",
                         "r01.jsonl"),
           "dmr05-031": (FORMS["dmr05-031"], "T1323",
                         "r05.jsonl"),
           "dmr05-063": (FORMS["dmr05-063"], "T1324",
                         "r05.jsonl")}
ALIASES = {}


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
            ALIASES.get(tid)


def test_identity_not_stale():
    for tid, (form, _t, _f) in TARGETS.items():
        assert canon_id(tid) == tid
        assert aliases_for(form["name"], tid) == []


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
        if "spell" in form:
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
        if form.get("power"):
            assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        if form.get("races"):
            assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_mojito_swap(rules):
    """登録済みモヒート: 相手が選んだ手札の
    クリーチャー（T005）と自分のクリーチャー
    （T001）を入れ替える。"""
    e = _build(rules,
               {"bz": ["dmr01-004", "T001"],
                "hand": ["T005", "T523"]},
               {"deck": ["T001"] * 15})
    picks = ["T005", "T001"]
    for _ in range(600):
        if "T005" in _defns(e, "bz", 0):
            break
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_cards" and picks:
            want = picks.pop(0)
            idx = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == want]
            assert idx
            e.answer(idx[:1])
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T005" in _defns(e, "bz", 0)
    assert "T001" in _defns(e, "hand", 0)
    assert "dmr01-004" in _defns(e, "bz", 0)


def test_registered_ikkiuchi_destroy(rules):
    """登録済みイッキウチ: 見せた T1033
    （コスト10）より小さい T1319（コスト7）を
    破壊し、コスト10の T1033 は残る。"""
    e = _build(rules,
               {"hand": ["dmr05-063", "T1033"],
                "mana": ["T005"] * 3},
               {"bz": ["T1319", "T1033"], "deck": ["T001"] * 15})
    cast = False
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:dmr05-063" in keys:
            e.answer([keys.index("play:dmr05-063")])
            cast = True
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert cast
    for _ in range(50):
        if "T1319" in _defns(e, "graveyard", 1):
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1319" in _defns(e, "graveyard", 1)
    assert "T1033" in _defns(e, "bz", 1)
