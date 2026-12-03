"""語彙パイロット第496弾（cards 側）:
during_attack_restriction（攻撃中、相手は
クリーチャーを出せない、pure 2件全件）
— 対象:
- dmr18-008 メガ・タイマン・ドラゴン
  （proto T1351 型、alias 無し）
- dmex19-m6 メテヲシャワァ・ヲヲロラシアタァ
  （proto T1352 型、alias dmrp15-km2）

形は tests/test_vocab_pilot496.py の
FORM 群参照（ドリフト: 攻撃誘発の
modify deny enter_bz ＋ duration
during_attack。追加語彙・エンジン
変更なし）。

ラウンド530で登録済み（新規登録2件・
alias 畳み込み0件・差し戻し0・stale 0。
converted 10,519→10,521 / rejects
1,783→1,781、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
during_attack_restriction は完全解消。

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
from tests.test_vocab_pilot496 import FORMS, _attack_until_block, _build, _drive, _hand_cid  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "during_attack_restriction"
TARGETS = {"dmr18-008": (FORMS["dmr18-008"], "T1351",
                         "r18.jsonl"),
           "dmex19-m6": (FORMS["dmex19-m6"], "T1352",
                         "ex19.jsonl")}
ALIASES = {"dmr18-008": [], "dmex19-m6": ["dmrp15-km2"]}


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
        if "vividraw" in form:
            assert d.vividraw is not None
        proto = proto_card(tid_proto)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities",
                  "vividraw"):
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


def test_registered_taiman_denies_enter_during_attack(rules):
    """登録済みタイマン: アタック中、相手は
    手札からクリーチャーを出せない。"""
    e = _build(rules,
               {"bz": ["dmr18-008"], "deck": ["T001"] * 10},
               {"bz": ["T004"], "hand": ["T001"],
                "deck": ["T001"] * 15})
    seen = {}

    def check(e):
        seen["permits"] = e.permits(_hand_cid(e, 1, "T001"),
                                     "enter_bz")

    _attack_until_block(e, "dmr18-008", check)
    assert seen["permits"] is False


def test_registered_meteo_cip_draws_three(rules):
    """登録済みメテヲ: 出た時、カードを
    3枚引く。"""
    e = _build(rules,
               {"hand": ["dmex19-m6"],
                "mana": ["T005"] * 4 + ["T047"] * 3,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    before = len(e.zlist("hand", 0))
    _drive(e, play="dmex19-m6",
           stop=lambda e: len(e.zlist("hand", 0)) >= before + 2)
    assert len(e.zlist("hand", 0)) == before - 1 + 3
