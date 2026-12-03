"""語彙パイロット第493弾（cards 側）:
first_turn_attack_trigger（この
クリーチャーが出たターンに攻撃する時、
pure 2件全件）— 対象:
- dm26rp3-s010 祝え！冥帝王 ダイジュ・
  ディダノス（proto T1347 型、alias
  dm26rp3-sec011 は独立した rejects 行
  あり → alias 畳み込み1件）

形は tests/test_vocab_pilot493.py の
FORM 群参照（ドリフト: entered_this_turn
フィルタ＋確立形の束。追加語彙・
エンジン変更なし）。

ラウンド527で登録済み（新規登録1件・
alias 畳み込み1件・差し戻し0・stale 0。
converted 10,515→10,516 / rejects
1,789→1,787、登録形は提出形と完全一致
〔source 以外の全フィールド〕）。
first_turn_attack_trigger は完全解消。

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
from tests.test_vocab_pilot493 import FORMS, _build, _drive  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "first_turn_attack_trigger"
TARGETS = {"dm26rp3-s010": (FORMS["dm26rp3-s010"], "T1347",
                            "26rp3.jsonl")}
ALIASES = {"dm26rp3-s010": ["dm26rp3-sec011"]}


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
        assert "dm26rp3-sec011" not in ids  # alias 行も除去済み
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
    assert canon_id("dm26rp3-sec011") == "dm26rp3-s010"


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
        proto = proto_card(tid_proto)
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid, (form, _t, f) in TARGETS.items():
        off = _official(tid, f)
        assert off["name"].startswith(form["name"])
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert off["text"] == form["text"]
        assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_daiju_entered_turn_discards(rules):
    """登録済みダイジュ: 出たターンに
    攻撃すると、相手は手札をすべて捨てる。"""
    e = _build(rules,
               {"hand": ["dm26rp3-s010"],
                "mana": ["T008", "T005", "T001"] + ["T005"] * 9,
                "deck": ["T001"] * 10},
               {"hand": ["T001", "T002", "T003"],
                "deck": ["T001"] * 15})
    _drive(e, play="dm26rp3-s010", atk="dm26rp3-s010",
           stop=lambda e: len(e.zlist("graveyard", 1)) >= 3)
    gy = sorted(e.s.cards[c].defn for c in e.zlist("graveyard", 1))
    assert gy == ["T001", "T002", "T003"]


def test_registered_daiju_opp_cannot_attack_player(rules):
    """登録済みダイジュ: 場にある間、相手の
    クリーチャーは自分を攻撃できない。"""
    e = _build(rules,
               {"bz": ["dm26rp3-s010"], "deck": ["T001"] * 10},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    opp = e.bz_tops(1)[0]
    assert not e.permits(opp, "attack_player")
