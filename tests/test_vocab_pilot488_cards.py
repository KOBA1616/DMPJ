"""語彙パイロット第488弾（cards 側）:
infinite_spell_cost_for_opponent
（相手の呪文を唱えるコストは無限、
pure 2件全件）— 対象:
- dm23ex1-043 戦武の無限皇 ジャッキー /
  「俺たちの夢は終わらねぇ！」
  （proto T1336 型、alias dm22ex1-065 /
  dmbd17-001）
- dmex16-007 無限皇 ジャッキー
  （proto T1337 型、alias dmr10-v02）

形は tests/test_vocab_pilot488.py の
FORM 群参照（ドリフト: 常在型 static
{affects: {owner: opp, zone: hand,
filter: {types: [spell]}}, mod:
{cost: 9999}}〔dmbd17-teki005 の
cost: 2 の確立形で無限を受ける〕。
追加語彙・エンジン変更なし）。

ラウンド522で登録済み（新規登録2件・
alias 畳み込み0件〔dm22ex1-065 /
dmbd17-001 は source.aliases に記録、
別行なし〕・差し戻し0・stale 0。
converted 10,506→10,508 / rejects
1,798→1,796、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
infinite_spell_cost_for_opponent は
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
from tests.test_vocab_pilot488 import FORMS, _build, _defns, _drive, _opp_main_keys  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "infinite_spell_cost_for_opponent"
TARGETS = {"dm23ex1-043": (FORMS["dm23ex1-043"], "T1336",
                           "23ex1.jsonl"),
           "dmex16-007": (FORMS["dmex16-007"], "T1337",
                          "ex16.jsonl")}
ALIASES = {"dm23ex1-043": ["dm22ex1-065", "dmbd17-001"],
           "dmex16-007": ["dmr10-v02"]}
# identity の名前照合はツインパクトの結合名で行う
NAMES = {"dm23ex1-043": "戦武の無限皇 ジャッキー / "
                        "「俺たちの夢は終わらねぇ！」",
         "dmex16-007": "無限皇 ジャッキー"}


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
        assert aliases_for(NAMES[tid], tid) == ALIASES[tid]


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
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "faces" in form:
            fa = form["faces"][0]["abilities"]
            assert d.faces[0].abilities[-len(fa):] == fa
            assert d.faces[1].spell == form["faces"][1]["spell"]
        proto = proto_card(tid_proto)
        for k in ("faces", "name", "types", "civs", "cost",
                  "power", "races", "mana", "text",
                  "keywords", "abilities", "spell"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"] == NAMES[tid]
        if "faces" in form:
            assert len(off["faces"]) == 2
            for face_form, face_off in zip(form["faces"],
                                           off["faces"]):
                assert face_off["name"] == face_form["name"]
                assert int(face_off["cost"]) == face_form["cost"]
                assert face_off["text"] == face_form["text"]
                if face_form.get("power"):
                    assert int(face_off["power"]) == \
                        face_form["power"]
                if face_form.get("races"):
                    assert face_off["race"].split("/") == \
                        face_form["races"]
        else:
            assert int(off["cost"]) == form["cost"]
            assert int(off["power"]) == form["power"]
            assert off["text"] == form["text"]
            assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_mugen_blocks_opp_spells(rules):
    """登録済み無限皇 ジャッキー: 相手は
    マナ10枚あっても呪文 T006 を唱えられ
    ない。クリーチャーは召喚できる。"""
    keys = _opp_main_keys(rules, "dmex16-007")
    assert "play:T006" not in keys
    assert "play:T001" in keys


def test_registered_jacky_spell_face_battle(rules):
    """登録済みジャッキーの呪文面: 手札から
    唱え、T915 を出して相手 T001 と
    バトルさせる（相打ちでともに墓地へ）。"""
    e = _build(rules,
               {"hand": ["dm23ex1-043", "T915"],
                "mana": ["T005"] + ["T001"] * 5,
                "deck": ["T001"] * 10},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive(e, play="play:dm23ex1-043:1",
           stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert "T915" in _defns(e, "graveyard", 0)
    assert "T001" in _defns(e, "graveyard", 1)
    assert "dm23ex1-043" in _defns(e, "graveyard", 0)
