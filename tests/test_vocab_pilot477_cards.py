"""語彙パイロット第477弾（cards 側）:
shield_manipulation（pure 4件全件）— 対象:
- dmrp07-028 アゲアゲ・マイコー（proto T1305 型）
- dmr18-016 アクア警備員 ラスト（proto T1306 型）
- dmr18-024 雪精 バケラッタ（相手固定の変種）
- dmr19-061 ガチャンコ ミニロボ３号（見る＋may）

形は tests/test_vocab_pilot477.py の FORM 群参照
（ドリフト: move / shuffle / delayed_trigger /
owner_of の確立部品の組み合わせ。追加語彙・
エンジン変更なし）。

ラウンド511で登録済み（新規登録4件・alias
畳み込み0・差し戻し0・stale 0。converted
10,475→10,479 / rejects 1,829→1,825、登録形は
提出形と完全一致〔source 以外の全フィールド〕）。
shield_manipulation は完全解消。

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
from dmsim.cards.defs import DATA, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot477 import (  # noqa: E402
    FORM_BAKERATTA, FORM_LAST, FORM_MAIKO, FORM_MINIROBO, _norm)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "shield_manipulation"
TARGETS = {"dmrp07-028": (FORM_MAIKO, "T1305", "rp07.jsonl"),
           "dmr18-016": (FORM_LAST, "T1306", "r18.jsonl"),
           "dmr18-024": (FORM_BAKERATTA, None, "r18.jsonl"),
           "dmr19-061": (FORM_MINIROBO, None, "r19.jsonl")}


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


def test_identity_not_stale():
    for tid in TARGETS:
        assert canon_id(tid) == tid
        assert aliases_for(TARGETS[tid][0]["name"], tid) == []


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
            _norm(form["abilities"])
        if tid_proto:
            proto = proto_card(tid_proto)
            assert proto["name"] == form["name"]
            for k in ("types", "civs", "cost", "power", "races",
                      "mana", "text", "abilities"):
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        if form.get("power"):
            assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive_summon(e, card, pick_defn, stop, may_yes=True,
                  limit=400):
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" \
                and f"play:{card}" in keys:
            e.answer([keys.index(f"play:{card}")])
            played = True
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == pick_defn),
                       None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif "yes" in keys and may_yes:
            e.answer([keys.index("yes")])
        elif "no" in keys and not may_yes:
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


import pytest  # noqa: E402


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_round511_bakeratta_registered_behavior(rules):
    """登録済みバケラッタ: 出た時、自分の山札の
    上から1枚をマナに置き、相手のシールドは
    相手の山札の一番下へ、相手は新しいシールド
    を置く。"""
    e = _build(rules,
               {"hand": ["dmr18-024"], "mana": ["T001"] * 5,
                "deck": ["T001"] * 15},
               {"shield": ["T068"] + ["T001"] * 4,
                "deck": ["T001"] * 15})
    mana0 = len(_defns(e, "mana", 0))
    _drive_summon(e, "dmr18-024", "T068",
                  stop=lambda e: _defns(e, "deck", 1)
                  and _defns(e, "deck", 1)[-1] == "T068")
    assert _defns(e, "deck", 1)[-1] == "T068"
    assert len(_defns(e, "shield", 1)) == 5
    assert len(_defns(e, "mana", 0)) == mana0 + 1  # 山札上1枚をマナへ


def test_round511_minirobo_registered_behavior(rules):
    """登録済みミニロボ３号: 出た時、相手の
    シールドを見て、置き直すと相手の山札の
    一番下へ行き、相手は新しいシールドを置く。"""
    e = _build(rules,
               {"hand": ["dmr19-061"], "mana": ["T003"] * 3,
                "deck": ["T001"] * 15},
               {"shield": ["T068"] + ["T001"] * 4,
                "deck": ["T001"] * 15})
    _drive_summon(e, "dmr19-061", "T068",
                  stop=lambda e: _defns(e, "deck", 1)
                  and _defns(e, "deck", 1)[-1] == "T068")
    assert _defns(e, "deck", 1)[-1] == "T068"
    assert len(_defns(e, "shield", 1)) == 5
