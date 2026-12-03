"""語彙パイロット第503弾（cards 側）:
reveal_until_spells_free_cast（呪文が
出るまで山札を表向きにし、その呪文を
コストを支払わずに唱える、pure 2件全件）
— 対象:
- dm22ex1-005 甲型龍帝式 キリコ３
  （proto T1365 型、alias dmx17-s01 は
  独立した rejects 行なし）
- dmex13-003 不可思議 ビダダ魔ン
  （proto T1366 型、alias 無し）

形は tests/test_vocab_pilot503.py の FORM
参照（ドリフト: op reveal_until＋shuffle＋
play_free。追加語彙・エンジン変更なし）。

ラウンド537で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,531→10,533 /
rejects 1,769→1,767）。
reveal_until_spells_free_cast は完全解消。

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
from tests.test_vocab_pilot503 import FORMS, PROTO_OF, _build, _drive, _zone_defns  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "reveal_until_spells_free_cast"
KIRIKO = "dm22ex1-005"
BIDADA = "dmex13-003"
ALIASES = {KIRIKO: ["dmx17-s01"], BIDADA: []}
OFFICIAL_FILE = {KIRIKO: "22ex1.jsonl", BIDADA: "ex13.jsonl"}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_family_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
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
    for tid in (*FORMS, *[al for als in ALIASES.values()
                          for al in als]):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_submit_form_parse_and_match_proto():
    for tid, form in FORMS.items():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "evolve_from", "mugen_climb", "text",
                  "keywords", "abilities"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, form in FORMS.items():
        off = _official(tid, OFFICIAL_FILE[tid])
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert int(str(off["power"]).rstrip("+")) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_kiriko_reveals_and_casts_three_spells(rules):
    """登録済み甲型龍帝式 キリコ３: 出た時、
    手札をすべて山札の下に置き、呪文3枚を
    公開して無料で唱える。"""
    e = _build(rules,
               {"hand": [KIRIKO, "T008"], "mana": ["T010"] * 8,
                "bz": ["T063"],
                "deck": ["T003", "T001", "T003", "T012"]
                + ["T001"] * 11},
               {"deck": ["T001"] * 15})
    st = _drive(e, play=KIRIKO,
                stop=lambda e: len(_zone_defns(e, "graveyard", 0)) >= 3)
    assert st.get("played")
    assert sorted(_zone_defns(e, "graveyard", 0)) == \
        ["T003", "T003", "T012"]
    assert "T008" in _zone_defns(e, "deck", 0)


def test_registered_bidada_casts_opponents_revealed_spell(rules):
    """登録済み不可思議 ビダダ魔ン: 攻撃する時、
    相手が呪文（T003）まで公開して墓地に置き、
    自分がそれを無料で唱えて2枚引く。呪文は
    持ち主の墓地に残る。"""
    e = _build(rules,
               {"bz": [BIDADA], "deck": ["T001"] * 15},
               {"deck": ["T001", "T003"] + ["T001"] * 13})
    hand_before = len(_zone_defns(e, "hand", 0))
    st = _drive(e, attack=BIDADA,
                stop=lambda e: len(_zone_defns(e, "hand", 0))
                >= hand_before + 2)
    assert st.get("attacked")
    assert "T003" in _zone_defns(e, "graveyard", 1)
    assert len(_zone_defns(e, "hand", 0)) == hand_before + 2
