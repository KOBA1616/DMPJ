"""語彙パイロット第512弾（cards 側）:
shield_event_condition（シールドが墓地に
置かれたことを条件にする、pure 2件全件）
— 履歴式 turn_count への kind:
shield_to_graveyard の追加
（defs / schema / エンジン / Rust ソース同期）。
— 対象:
- dmx11-025 乾杯の堕天カリイサビラ
  （proto T1382 型、alias dmd08-020）を登録
- dmx11-027 結納の堕天 ノシーレ
  （proto T1383 型、alias なし）を登録

形は tests/test_vocab_pilot512.py の FORM
参照（turn_count {kind: shield_to_graveyard}
＋ filter。墓地から新しいシールドとして
加えるのは move {to: shield, reason: charge}、
墓地からの自己登場は zone: graveyard の
誘発＋ play_free {ref: self}）。

ラウンド546で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,548→10,550 /
rejects 1,752→1,750）。
shield_event_condition は完全解消。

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
from tests.test_vocab_pilot512 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _drive_turns, _prepare_turn,
    _run_ops, _zone_defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "shield_event_condition"
KARISA = "dmx11-025"
NOSHILE = "dmx11-027"
ALIASES = {KARISA: ["dmd08-020"], NOSHILE: []}
OFFICIAL_FILE = {KARISA: "x11.jsonl", NOSHILE: "x11.jsonl"}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_family_fully_resolved():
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
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities", "keywords"):
            if k in form:
                assert proto[k] == form[k], k
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]


def test_official_row_consistency():
    for tid, form in FORMS.items():
        off = _official(tid, OFFICIAL_FILE[tid])
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert off["text"] == form["text"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_karisa_adds_shield(rules):
    """登録済みカリイサビラ: そのターンに自分の
    シールドが墓地に置かれたら、ターンの終わりに
    墓地の闇のコマンドを新しいシールドとして
    加えられる。"""
    e = _build(rules,
               {"bz": [KARISA], "shield": [KARISA],
                "graveyard": [KARISA]},
               {})
    _prepare_turn(e)
    _run_ops(e, [{"op": "move",
                  "select": {"zone": "shield", "owner": "you",
                             "count": 1},
                  "to": "graveyard", "reason": "put"}])
    assert len(e.s.turn_counters.get("shield_grave:0", [])) == 1
    yes = _drive_turns(e)
    assert 0 in yes
    assert _zone_defns(e, "shield", 0) == [KARISA]
    assert _zone_defns(e, "graveyard", 0) == [KARISA]


def test_registered_noshile_enters_from_graveyard(rules):
    """登録済みノシーレ: 墓地にあり、そのターン中に
    闇のコマンドが自分のシールドゾーンから墓地に
    置かれていたら、ターンの終わりに出せる。"""
    e = _build(rules,
               {"bz": ["T001"], "graveyard": [NOSHILE],
                "shield": [KARISA]},
               {})
    _prepare_turn(e)
    _run_ops(e, [{"op": "move",
                  "select": {"zone": "shield", "owner": "you",
                             "count": 1},
                  "to": "graveyard", "reason": "put"}])
    yes = _drive_turns(e)
    assert 0 in yes
    assert NOSHILE in _zone_defns(e, "bz", 0)
