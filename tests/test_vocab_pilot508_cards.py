"""語彙パイロット第508弾（cards 側）:
extremal_cost_selection（コストが一番大きい
カードを選ぶ、pure 2件全件）— セレクタ
extremal への max_cost / min_cost 追加
（defs / schema / エンジン）。
— 対象:
- dmex15-b064 ブラック・タッチ
  （proto T1375 型、alias dmr22-016 は
  独立した rejects 行なし）
- dm25ex2-043 夢の兵器 デュエロウ /
  イッツ・ショータイム
  （proto T1376 型、alias 無し）

形は tests/test_vocab_pilot508.py の FORM
参照（extremal max_cost は本弾で追加、
cost_of 参照は dmex17-cho34 先例、
play_free player: opp は dm32-019 先例）。

ラウンド542で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0件。converted 10,541→10,543 /
rejects 1,759→1,757）。
extremal_cost_selection は完全解消。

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
from tests.test_vocab_pilot508 import (  # noqa: E402
    FORMS, PROTO_OF, _build, _bz_defns, _drive, _expand_discard,
    _zone_defns)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "extremal_cost_selection"
BLACKTOUCH = "dmex15-b064"
DUEROW = "dm25ex2-043"
ALIASES = {BLACKTOUCH: ["dmr22-016"], DUEROW: []}
OFFICIAL_FILE = {BLACKTOUCH: "ex15.jsonl",
                 DUEROW: "25ex2.jsonl"}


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
        proto = proto_card(PROTO_OF[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities", "spell",
                  "keywords", "faces"):
            if k in form:
                assert proto[k] == form[k], k
        if "faces" in form:
            assert len(d.faces) == len(form["faces"])
            for df, ff in zip(d.faces, form["faces"]):
                if "abilities" in ff:
                    assert df.abilities[-len(ff["abilities"]):] == \
                        _expand_discard(ff["abilities"])
                if "spell" in ff:
                    assert df.spell == _expand_discard(ff["spell"])
        else:
            if "abilities" in form:
                assert d.abilities[-len(form["abilities"]):] == \
                    _expand_discard(form["abilities"])
            if "spell" in form:
                assert d.spell == _expand_discard(form["spell"])


def test_official_row_consistency():
    off = _official(BLACKTOUCH, OFFICIAL_FILE[BLACKTOUCH])
    form = FORMS[BLACKTOUCH]
    assert off["name"] == form["name"]
    assert int(off["cost"]) == form["cost"]
    assert off["text"] == form["text"]
    off = _official(DUEROW, OFFICIAL_FILE[DUEROW])
    form = FORMS[DUEROW]
    assert off["name"] == form["name"]
    f0, f1 = off["faces"]
    c0, c1 = form["faces"]
    assert f0["name"] == c0["name"]
    assert int(f0["cost"]) == c0["cost"]
    assert int(str(f0["power"]).rstrip("+")) == c0["power"]
    assert f0["race"].split("/") == c0["races"]
    assert f1["name"] == c1["name"]
    assert int(f1["cost"]) == c1["cost"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_blacktouch_discards_max_cost_and_returns(rules):
    """登録済みブラック・タッチ: 相手の手札から
    コスト最大の T683 だけが捨てられ、墓地の
    T277 が手札に戻る。"""
    e = _build(rules,
               {"hand": [BLACKTOUCH], "mana": ["T008"] * 5,
                "graveyard": ["T277"], "deck": ["T001"] * 15},
               {"hand": ["T001", "T683"], "deck": ["T001"] * 15})
    st = _drive(e, play=BLACKTOUCH,
                stop=lambda e: "T277" in _zone_defns(e, "hand", 0))
    assert st.get("played")
    assert "T683" in _zone_defns(e, "graveyard", 1)
    assert "T001" in _zone_defns(e, "hand", 1)
    assert "T277" in _zone_defns(e, "hand", 0)


def test_registered_duerow_cip_draws(rules):
    """登録済みデュエロウ: 出た時、自分は
    2枚引き、相手は1枚引く。"""
    e = _build(rules,
               {"hand": [DUEROW],
                "mana": ["T077"] + ["T001"] * 4,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    h0 = len(e.zlist("hand", 0))
    h1 = len(e.zlist("hand", 1))
    st = _drive(e, play=f"{DUEROW}:0",
                stop=lambda e: len(e.zlist("hand", 0)) == h0 + 1
                and len(e.zlist("hand", 1)) >= h1 + 1)
    assert st.get("played")
    assert DUEROW in _bz_defns(e, 0)
    assert len(e.zlist("hand", 0)) == h0 + 1
    assert len(e.zlist("hand", 1)) >= h1 + 1


def test_registered_duerow_spell_face_puts_and_answers(rules):
    """登録済みイッツ・ショータイム: 相手が
    T001・T683 を出し（進化 T058 は候補に
    出ない）、自分がコスト10以上の T683 を
    無料召喚する。"""
    e = _build(rules,
               {"hand": [DUEROW, "T683"],
                "mana": ["T077"] + ["T001"] * 7,
                "deck": ["T001"] * 15},
               {"hand": ["T001", "T683", "T058"],
                "deck": ["T001"] * 15})
    played = False
    for _ in range(300):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if "T683" in _bz_defns(e, 0) \
                and DUEROW in _zone_defns(e, "graveyard", 0):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if not played and kind == "main" \
                and f"play:{DUEROW}:1" in keys:
            e.answer([keys.index(f"play:{DUEROW}:1")])
            played = True
        elif kind == "choose_cards" and d["player"] == 1:
            assert not any("T058" in k for k in keys)
            e.answer(list(range(len(keys))))
        elif "yes" in keys and "no" in keys:
            e.answer([keys.index("yes")])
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
    assert played
    assert sorted(_bz_defns(e, 1)) == ["T001", "T683"]
    assert "T058" in _zone_defns(e, "hand", 1)
    assert _bz_defns(e, 0) == ["T683"]
    assert DUEROW in _zone_defns(e, "graveyard", 0)
