"""語彙パイロット第494弾（cards 側）:
face_down_mana（裏向きのマナゾーンの
カード、pure 2件全件）— 対象:
- dm26ex2-pr009 策士のシダン ニャハン
  （proto T1348 型、alias dm24bd6-008 /
  dm26ex2-pr009cho / promoy24-086）
- dm26rp1-sp001 「奇妙」の頂天
  クリス=バアル（proto T1349 型、alias
  dm24sp2-002 / dm24sp2-td02）

形は tests/test_vocab_pilot494.py の
FORM 群参照（ドリフト: move の
face_down: true＋裏向きマナの count。
追加語彙・エンジン変更なし）。

ラウンド528で登録済み（新規登録2件・
alias 畳み込み0件・差し戻し0・stale 0。
converted 10,516→10,518 / rejects
1,787→1,785、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
face_down_mana は完全解消。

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
from tests.test_vocab_pilot494 import FORMS, _build, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "face_down_mana"
TARGETS = {"dm26ex2-pr009": (FORMS["dm26ex2-pr009"], "T1348",
                             "26ex2.jsonl"),
           "dm26rp1-sp001": (FORMS["dm26rp1-sp001"], "T1349",
                             "26rp1.jsonl")}
ALIASES = {"dm26ex2-pr009": ["dm24bd6-008", "dm26ex2-pr009cho",
                             "promoy24-086"],
           "dm26rp1-sp001": ["dm24sp2-002", "dm24sp2-td02"]}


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
        if "free_if" in form:
            assert d.free_if == form["free_if"]
        proto = proto_card(tid_proto)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities",
                  "free_if"):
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


def test_registered_nyahan_puts_facedown_mana(rules):
    """登録済みニャハン: 出た時、手札1枚を
    裏向きにマナゾーンに置ける。"""
    e = _build(rules,
               {"hand": ["dm26ex2-pr009", "T001"],
                "mana": ["T005"] * 2, "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    before = len(e.zlist("mana", 0))
    _drive(e, play="dm26ex2-pr009",
           stop=lambda e: len(e.zlist("mana", 0)) > before)
    mana = e.zlist("mana", 0)
    assert len(mana) == before + 1
    assert len([c for c in mana if e.s.cards[c].face_down]) == 1


def test_registered_baal_free_if_five_facedown(rules):
    """登録済みバアル: 裏向きマナ5枚で
    無料召喚の選択肢が出る。"""
    e = _build(rules,
               {"hand": ["dm26rp1-sp001"], "mana": ["T005"] * 5,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    for c in e.zlist("mana", 0):
        e.s.cards[c].face_down = True
    for _ in range(200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            assert "play:dm26rp1-sp001:free" in keys
            e.answer([keys.index("play:dm26rp1-sp001:free")])
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    _drive(e, stop=lambda e: any(
        e.s.cards[c].defn == "dm26rp1-sp001"
        for c in e.zlist("bz", 0)))
    assert all(not e.s.cards[c].tapped
               for c in e.zlist("mana", 0))
