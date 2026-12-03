"""語彙パイロット第504弾（cards 側）:
attacker_restriction（攻撃できるクリーチャーを
種族・文明で制限する、pure 2件全件）
— 対象:
- dmx26-051 熱血龍 ドロドロ・ゲキカレーカラ・
  カレパン（proto T1367 型、alias dmr15-047 は
  独立した rejects 行なし）
- promoy3-002 電脳聖霊グラリス
  （proto T1368 型、alias promoy3-036 は
  独立した rejects 行なし）

形は tests/test_vocab_pilot504.py の FORM
参照（ドリフト: deny be_attacked の other
フィルタ not_race_has / {civs_of: self}。
追加語彙・エンジン変更なし）。

ラウンド538で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,533→10,535 /
rejects 1,767→1,765）。
attacker_restriction は完全解消。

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
from tests.test_vocab_pilot504 import FORMS, PROTO_OF, _build, _cid  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "attacker_restriction"
DORODORO = "dmx26-051"
GULARIS = "promoy3-002"
ALIASES = {DORODORO: ["dmr15-047"], GULARIS: ["promoy3-036"]}
OFFICIAL_FILE = {DORODORO: "x26.jsonl", GULARIS: "promoy3.jsonl"}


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
                  "mana", "text", "abilities"):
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


def test_registered_dorodoro_only_dragons_can_attack(rules):
    """登録済みドロドロ: ドラゴンでない
    クリーチャーは攻撃できず、ドラゴンは
    攻撃できる。"""
    e = _build(rules,
               {"bz": [DORODORO]},
               {"bz": ["T001", "T277"]})
    target = _cid(e, 0, DORODORO)
    assert e.permits(target, "be_attacked",
                     _cid(e, 1, "T001")) is False
    assert e.permits(target, "be_attacked",
                     _cid(e, 1, "T277")) is True


def test_registered_gularis_same_civ_cannot_attack(rules):
    """登録済みグラリス: 自分のクリーチャーは
    同じ文明のクリーチャーから攻撃されない。"""
    e = _build(rules,
               {"bz": [GULARIS, "T015"]},
               {"bz": ["T015", "T005", "T009"]})
    ally = _cid(e, 0, "T015")
    gularis = _cid(e, 0, GULARIS)
    assert e.permits(ally, "be_attacked",
                     _cid(e, 1, "T015")) is False
    assert e.permits(ally, "be_attacked",
                     _cid(e, 1, "T005")) is True
    assert e.permits(gularis, "be_attacked",
                     _cid(e, 1, "T009")) is False
    assert e.permits(gularis, "be_attacked",
                     _cid(e, 1, "T005")) is True
