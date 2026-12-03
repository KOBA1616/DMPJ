"""語彙パイロット第505弾（cards 側）:
evolve_from_self_cost_reduce（このクリーチャー
から進化するクリーチャーのコストを少なくする、
pure 2件全件）— mod evo_reduce（第234弾）＋
filter 形の小拡張（defs/schema/エンジン）。
— 対象:
- dm25ex1-058 ハトメラル（proto T1369 型、
  alias 無し）
- dm25ex3-049 コッコ・超魂・ルピア
  （proto T1370 型、alias dm25rp1-041 は
  独立した rejects 行なし）

形は tests/test_vocab_pilot505.py の FORM
参照（evo_reduce に filter を追加。コッコの
first_time は能力レベル〔when の外〕に置く
確立形。when の中に書くと submit の JSON
スキーマ追加プロパティ検査で弾かれる
〔第505弾で修正〕。エンジンも ab.get の
能力レベルで読む）。

ラウンド539で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,535→10,537 /
rejects 1,765→1,763）。
evolve_from_self_cost_reduce は完全解消。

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
from tests.test_vocab_pilot505 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _cid, _play, _zone_defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "evolve_from_self_cost_reduce"
HATOMERARU = "dm25ex1-058"
KOKKO = "dm25ex3-049"
ALIASES = {HATOMERARU: [], KOKKO: ["dm25rp1-041"]}
OFFICIAL_FILE = {HATOMERARU: "25ex1.jsonl", KOKKO: "25ex3.jsonl"}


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


def test_registered_hatomeraru_gated_reduce(rules):
    """登録済みハトメラル: evo_reduce は gated に
    積まれ、水の進化（T077・コスト3）は1マナで
    出せる。"""
    e = _build(rules,
               {"bz": [HATOMERARU], "hand": ["T077"],
                "mana": ["T010"]},
               {"deck": ["T001"] * 15})
    base = _cid(e, 0, HATOMERARU)
    ch = e.chars_ro(base)
    assert ch["evo_reduce"] == 0
    assert ch["evo_gated"] == [[2, {"civs": ["water"]}, 0]]
    paid = _play(e, "T077")
    assert paid == 1
    assert "T077" in _zone_defns(e, "bz", 0)


def test_registered_hatomeraru_no_reduce_for_fire(rules):
    """登録済みハトメラル: 水のクリーチャーから
    進化できる火の進化（T281・コスト5）は軽減を
    受けず、マナ4枚では出せない。"""
    from tests.test_vocab_pilot505 import _main_keys
    e = _build(rules,
               {"bz": [HATOMERARU], "hand": ["T281"],
                "mana": ["T005"] * 4},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert not any(k.startswith("play:T281") for k in keys)


def test_registered_kokko_unconditional_reduce(rules):
    """登録済みコッコ: 無条件の evo_reduce 2。
    火の進化（T058・コスト6）は4マナで出せる。"""
    e = _build(rules,
               {"bz": [KOKKO], "hand": ["T058"],
                "mana": ["T005"] * 4},
               {"deck": ["T001"] * 15})
    base = _cid(e, 0, KOKKO)
    assert e.chars_ro(base)["evo_reduce"] == 2
    paid = _play(e, "T058")
    assert paid == 4
    assert "T058" in _zone_defns(e, "bz", 0)


def test_registered_kokko_battle_win_force_battle(rules):
    """登録済みコッコ: バトルに勝った時（タップした
    T001・パワー2000に勝つ）、相手の別の
    クリーチャー（T008・パワー1000）を選んで
    バトルさせ、破壊する。"""
    e = _build(rules,
               {"bz": [KOKKO], "deck": ["T001"] * 10},
               {"bz": ["T001", "T008"], "deck": ["T001"] * 15})
    for c in e.zlist("bz", 1):
        if e.s.cards[c].defn == "T001":
            e.s.cards[c].tapped = True
    attacked = {}
    for _ in range(1500):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        hit = [k for k in keys
               if k.startswith(f"attack:{KOKKO}:") and "T001" in k]
        if kind == "attack" and hit and not attacked:
            e.answer([keys.index(hit[0])])
            attacked["yes"] = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and "T008" in _zone_defns(e, "graveyard", 1):
            break
    assert attacked.get("yes")
    assert "T001" in _zone_defns(e, "graveyard", 1)
    assert "T008" in _zone_defns(e, "graveyard", 1)
    assert KOKKO in _zone_defns(e, "bz", 0)
