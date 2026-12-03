"""語彙パイロット第507弾（cards 側）:
compare_card_cost_to_count（公開したカードの
コストとマナゾーンの枚数を比較する、pure 2件
全件）— ドリフト（filter の cost_le に count
式を渡す形〔dm23ex2-055〕＋exists {ref,
filter} の条件分岐）。
— 対象:
- dm23bd4-005 裏斬隠裏蒼頭 バルガリスク
  （proto T1373 型、alias dmart17-005 は
  独立した rejects 行なし）
- dm22ex2-015 完全神核トリノ・アトム
  （proto T1374 型、alias 無し）

形は tests/test_vocab_pilot507.py の FORM
参照（ニンジャ・ストライク宣言は dm22bd1-017
の登録先例形、ターン開始誘発は when
{event: turn_start}＋if {is_turn: you}）。

ラウンド541で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,539→10,541 /
rejects 1,761→1,759）。
compare_card_cost_to_count は完全解消。
submit 時、トリノ・アトムに reason 警告
（play_free／原文に召喚・唱えるが無い）が
出たが、原文の「コストを支払わずに使って
もよい」は dmrp18-024 等の登録先例どおり
play_free が正形で、警告は「使う」を含ま
ない正規表現による誤検出と判断して登録した。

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
from tests.test_vocab_pilot507 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _drive, _expand_discard,
    _zone_defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "compare_card_cost_to_count"
BARUGARISUKU = "dm23bd4-005"
TORINO = "dm22ex2-015"
ALIASES = {BARUGARISUKU: ["dmart17-005"], TORINO: []}
OFFICIAL_FILE = {BARUGARISUKU: "23bd4.jsonl",
                 TORINO: "22ex2.jsonl"}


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
            _expand_discard(form["abilities"])
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities", "keywords"):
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


def test_registered_barugarisuku_cip_puts_cheap_dragon(rules):
    """登録済みバルガリスク: 出た時、山札の上
    （T277・コスト2のドラゴン）を公開して出す。"""
    e = _build(rules,
               {"hand": [BARUGARISUKU],
                "mana": ["T005"] + ["T001"] * 7,
                "deck": ["T277"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play=BARUGARISUKU,
                stop=lambda e: "T277" in _zone_defns(e, "bz", 0))
    assert st.get("played")
    assert "T277" in _zone_defns(e, "bz", 0)
    assert BARUGARISUKU in _zone_defns(e, "bz", 0)


def test_registered_barugarisuku_cip_non_dragon_to_mana(rules):
    """登録済みバルガリスク: 山札の上がドラゴン
    でない（T008）なら、タップしてマナへ。"""
    e = _build(rules,
               {"hand": [BARUGARISUKU],
                "mana": ["T005"] + ["T001"] * 7,
                "deck": ["T008"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play=BARUGARISUKU,
                stop=lambda e: "T008" in _zone_defns(e, "mana", 0))
    assert st.get("played")
    assert "T008" in _zone_defns(e, "mana", 0)
    assert "T008" not in _zone_defns(e, "bz", 0)
    mana_cid = next(c for c in e.zlist("mana", 0)
                    if e.s.cards[c].defn == "T008")
    assert e.s.cards[mana_cid].tapped


def test_registered_torino_turn_start_uses_revealed_card(rules):
    """登録済みトリノ・アトム: 自分のターンの
    はじめに公開した T277 を無料で出す。"""
    e = _build(rules,
               {"bz": [TORINO], "mana": ["T001"] * 3,
                "deck": ["T277"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e,
                stop=lambda e: "T277" in _zone_defns(e, "bz", 0))
    assert "T277" in _zone_defns(e, "bz", 0)
    assert "T277" not in _zone_defns(e, "mana", 0)


def test_registered_torino_turn_start_decline_goes_to_mana(rules):
    """登録済みトリノ・アトム: 公開した T277 を
    使わないとマナゾーンに置かれる。"""
    e = _build(rules,
               {"bz": [TORINO], "mana": ["T001"] * 3,
                "deck": ["T277"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, may_yes=False,
                stop=lambda e: "T277" in _zone_defns(e, "mana", 0)
                or "T277" in _zone_defns(e, "bz", 0))
    assert "T277" in _zone_defns(e, "mana", 0)
    assert "T277" not in _zone_defns(e, "bz", 0)


def test_registered_torino_discards_at_opponent_turn_end(rules):
    """登録済みトリノ・アトム: 相手のターンの
    終わりに手札の T008 を捨てる。"""
    e = _build(rules,
               {"bz": [TORINO], "hand": ["T008"],
                "mana": ["T001"] * 3, "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e,
                stop=lambda e: "T008" in _zone_defns(e, "graveyard", 0))
    assert "T008" in _zone_defns(e, "graveyard", 0)
