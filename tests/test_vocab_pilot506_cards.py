"""語彙パイロット第506弾（cards 側）:
face_down_shield（裏向きにして、新しいシールド
として持ち主のシールドゾーンに置く、pure 2件
全件）— ドリフト（move {to: shield, reason:
charge}＋replace {when: move to graveyard}）。
— 対象:
- dmrp05-035 グリングル・バインドル
  （proto T1371 型、alias 無し）
- dmrp06-013 久遠の戦い 蒸解
  （proto T1372 型、alias 無し）

形は tests/test_vocab_pilot506.py の FORM
参照（bz→shield の move は dm23bd7-043／
dmc68-009 の確立形、破壊置換は dmr06-020
ヤーラ・セ・ナイスの replace 形＋cmp 条件）。

ラウンド540で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,537→10,539 /
rejects 1,763→1,761）。face_down_shield は
完全解消。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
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
from tests.test_vocab_pilot506 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _cid, _drive, _zone_defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "face_down_shield"
GURINGURU = "dmrp05-035"
JOKAI = "dmrp06-013"
ALIASES = {GURINGURU: [], JOKAI: []}
OFFICIAL_FILE = {GURINGURU: "rp05.jsonl", JOKAI: "rp06.jsonl"}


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
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities", "spell",
                  "keywords"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, form in FORMS.items():
        off = _official(tid, OFFICIAL_FILE[tid])
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        if "power" in form:
            assert int(str(off["power"]).rstrip("+")) == \
                form["power"]
        assert off["text"] == form["text"]
        if "races" in form:
            assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_guringuru_shields_untapped_only(rules):
    """登録済みグリングル・バインドル: 相手の
    アンタップしている T001 が持ち主のシールド
    になり、タップした T002 は候補に出ない。"""
    e = _build(rules,
               {"hand": [GURINGURU], "mana": ["T004"] * 6,
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T002"], "deck": ["T001"] * 15})
    tapped_cid = _cid(e, 1, "T002")
    e.s.cards[tapped_cid].tapped = True
    n_shields = len(e.zlist("shield", 1))
    state = _drive(e, play=GURINGURU,
                   stop=lambda e: len(e.zlist("shield", 1))
                   > n_shields)
    assert state.get("played")
    assert len(e.zlist("shield", 1)) == n_shields + 1
    assert "T001" not in _zone_defns(e, "bz", 1)
    assert "T002" in _zone_defns(e, "bz", 1)
    seen = [cid for opts in state.get("choose_options", [])
            for cid in opts]
    assert tapped_cid not in seen


def test_registered_jokai_replaces_destroy_with_shield(rules):
    """登録済み蒸解: 防御側2体 > 攻撃側1体で、
    破壊される T002 が防御側のシールドになる。"""
    e = _build(rules,
               {"bz": ["T001"], "deck": ["T001"] * 15},
               {"bz": [JOKAI, "T002"], "deck": ["T001"] * 15})
    victim = _cid(e, 1, "T002")
    e.s.cards[victim].tapped = True
    n_shields = len(e.zlist("shield", 1))
    state = _drive(e, attack=("T001", "T002"),
                   stop=lambda e: len(e.zlist("shield", 1))
                   > n_shields
                   or "T002" in _zone_defns(e, "graveyard", 1))
    assert state.get("attacked")
    assert len(e.zlist("shield", 1)) == n_shields + 1
    assert "T002" not in _zone_defns(e, "graveyard", 1)
    assert JOKAI in _zone_defns(e, "bz", 1)


def test_registered_jokai_no_replace_when_not_outnumbering(rules):
    """登録済み蒸解の対照: 防御側2体 = 攻撃側2体
    では置換せず、T002 は墓地に置かれる。"""
    e = _build(rules,
               {"bz": ["T001", "T005"], "deck": ["T001"] * 15},
               {"bz": [JOKAI, "T002"], "deck": ["T001"] * 15})
    victim = _cid(e, 1, "T002")
    e.s.cards[victim].tapped = True
    n_shields = len(e.zlist("shield", 1))
    state = _drive(e, attack=("T001", "T002"),
                   stop=lambda e: len(e.zlist("shield", 1))
                   > n_shields
                   or "T002" in _zone_defns(e, "graveyard", 1))
    assert state.get("attacked")
    assert "T002" in _zone_defns(e, "graveyard", 1)
    assert len(e.zlist("shield", 1)) == n_shields
