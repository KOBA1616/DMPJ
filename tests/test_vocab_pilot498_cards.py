"""語彙パイロット第498弾（cards 側）:
stack_creatures_each_player（各プレイヤー
1人につき、そのプレイヤーのクリーチャーを
2体選び、そのうち1体をもう1体の下に
置いてもよい、pure 2件全件）
— 対象:
- dm26ex2-018 邪眼左神エンドレス
  （proto T1356 型、alias 無し）
- dm25ex3-rp2s02 六番龍 シックスフォール
  Par滝（proto T1357 型、alias
  dm25ex3-rp2sec03 / dm25rp2-s02 /
  dm25rp2-sec03 は独立行なし）

形は tests/test_vocab_pilot498.py の
FORM 群参照（ドリフト: プレイヤーごとの
may＋土台→下の順に選ぶ choose＋
put_under。追加語彙・エンジン変更なし）。

ラウンド532で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0。converted 10,522→10,524 /
rejects 1,779→1,777）。
stack_creatures_each_player は完全解消。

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
from tests.test_vocab_pilot498 import FORMS, _build, _drive, _scenario, _under_counts  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "stack_creatures_each_player"
ENDLESS = "dm26ex2-018"
SIXFALL = "dm25ex3-rp2s02"
ALIASES = {ENDLESS: [], SIXFALL: ["dm25ex3-rp2sec03", "dm25rp2-s02",
                                  "dm25rp2-sec03"]}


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
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []  # pure は完全解消
    for tid, form in FORMS.items():
        a = find(CONVERTED, tid)
        assert a is not None
        assert {k: v for k, v in a.items() if k != "source"} == \
            {"id": tid, **{k: v for k, v in form.items()
                           if k != "id"}}
        assert not (a.get("source") or {}).get("unsupported")
        assert ((a.get("source") or {}).get("aliases") or []) == \
            ALIASES[tid]


def test_identity_not_stale():
    for tid, als in ALIASES.items():
        assert canon_id(tid) == tid
        assert aliases_for(FORMS[tid]["name"], tid) == als
        for al in als:
            assert canon_id(al) == tid


def test_not_registered_anywhere_else():
    for tid in (ENDLESS, SIXFALL, *ALIASES[SIXFALL]):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, form in FORMS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert len(d.abilities) >= len(form["abilities"])
        proto = proto_card({"dm26ex2-018": "T1356",
                            "dm25ex3-rp2s02": "T1357"}[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, prod in ((ENDLESS, "26ex2.jsonl"),
                      (SIXFALL, "25ex3.jsonl")):
        off = _official(tid, prod)
        form = FORMS[tid]
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert int(str(off["power"]).rstrip("+")) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_endless_stacks_both_players(rules):
    """登録済みエンドレス: 出た時、両プレイヤーの
    クリーチャーがそれぞれ重なる。"""
    e = _scenario(rules, ENDLESS)
    _drive(e, play=ENDLESS,
           choose_pref=["T004", "T001", "T008", "T010"],
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == [1]
    assert _under_counts(e, 1) == [1]
    assert len(e.bz_tops(0)) == 2
    assert len(e.bz_tops(1)) == 1


def test_registered_sixfall_stacks_both_players(rules):
    """登録済みシックスフォール: 出た時、
    両プレイヤーのクリーチャーがそれぞれ重なる。"""
    e = _scenario(rules, SIXFALL)
    _drive(e, play=SIXFALL,
           choose_pref=["T004", "T001", "T008", "T010"],
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == [1]
    assert _under_counts(e, 1) == [1]
