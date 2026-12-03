"""語彙パイロット第497弾（cards 側）:
delayed_return（ターンの終わりに出した
クリーチャーを山札の下に置く、pure 2件全件）
— 対象:
- メラベンチャー・ザ・ジョニー
  （canon dm26ex4-cho012、proto T1353 型）
- promoy24-113 愛の終淵 ジャシン帝
  （proto T1354 型、alias 無し）

形は tests/test_vocab_pilot497.py の
FORM 群参照（ドリフト: play_free の
as 束縛＋delayed_trigger の turn_end
遅延帰還。追加語彙・エンジン変更なし）。

ラウンド531で登録（新規登録1件
〔promoy24-113〕・stale クリーンアップ
1件〔dm25ex2-008 の rejects 行。本体は
canon の dm26ex4-cho012 として登録済み
だった。submit が「変換済みなので飛ばす」
と返し、reopen で行を除去〕・alias
畳み込み0件・差し戻し0。converted
10,521→10,522 / rejects 1,781→1,779）。
delayed_return は完全解消。
登録済み cho012 の形は提出形と等価な別形
（filter は races の完全一致、出す処理は
move reason: put、ドロー数は draw
{count: {var: bottomed}}）のため、
ジョニーは登録形のフィールド照合と
実挙動で固定する。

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
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot497 import FORMS, _defn, _expanded  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "delayed_return"
JOHNNY = "dm26ex4-cho012"
JASHIN = "promoy24-113"
ALIASES = {JOHNNY: ["dm25ex2-008", "dm25ex2-chog06"], JASHIN: []}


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
    assert "dm25ex2-008" not in ids  # stale 行も除去済み
    # ジャシン帝: 登録形 == 提出形（source 以外の全フィールド）
    a = find(CONVERTED, JASHIN)
    assert a is not None
    form = FORMS[JASHIN]
    assert {k: v for k, v in a.items() if k != "source"} == \
        {"id": JASHIN, **{k: v for k, v in form.items()
                          if k != "id"}}
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == []
    # ジョニー: canon で登録済み（提出形と等価な別形）
    c = find(CONVERTED, JOHNNY)
    assert c is not None
    jf = FORMS[JOHNNY]
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "keywords"):
        assert c[k] == jf[k], k
    assert len(c["abilities"]) == 2
    assert not (c.get("source") or {}).get("unsupported")


def test_identity_not_stale():
    assert canon_id("dm25ex2-008") == JOHNNY
    assert canon_id(JOHNNY) == JOHNNY
    assert aliases_for(FORMS[JOHNNY]["name"], JOHNNY) == \
        ALIASES[JOHNNY]
    assert canon_id(JASHIN) == JASHIN
    assert aliases_for(FORMS[JASHIN]["name"], JASHIN) == []


def test_not_registered_anywhere_else():
    for tid in (JOHNNY, JASHIN, "dm25ex2-008", "dm25ex2-chog06"):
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
            _expanded(form["abilities"])
        proto = proto_card({"dm26ex4-cho012": "T1353",
                            "promoy24-113": "T1354"}[tid])
        assert proto["name"] == form["name"]
        for k in ("types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities",
                  "evolve_from"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    off = _official(JOHNNY, "26ex4.jsonl")
    form = FORMS[JOHNNY]
    assert off["name"].startswith(form["name"])  # 公式名は版表記つき
    assert int(off["cost"]) == form["cost"]
    assert int(off["power"]) == form["power"]
    assert off["text"] == form["text"]
    assert off["race"].split("/") == form["races"]
    off = _official(JASHIN, "promoy24.jsonl")
    form = FORMS[JASHIN]
    assert off["name"] == form["name"]
    assert int(off["cost"]) == form["cost"]
    assert int(off["power"]) == form["power"]
    assert off["text"] == form["text"]
    assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _jashin_drive(e, may_yes=True):
    """登録済みジャシン帝（p1）を出し、CIP を解決して
    ターン終わりに T1355 が山札の下へ行くまで進める。
    戻り値: 攻撃ステップで観測した選択肢の記録。"""
    seen = {}
    played = False
    for _ in range(1500):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if any(_defn(e, c) == "T1355" for c in e.zlist("deck", 1)):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if not played and kind == "main" \
                and f"play:{JASHIN}" in keys:
            e.answer([keys.index(f"play:{JASHIN}")])
            played = True
        elif kind == "attack" and e.s.active == 1 \
                and not seen.get("rush_checked"):
            seen["rush"] = "attack:T1355:player" in keys
            seen["rush_checked"] = True
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
        elif kind in ("choose_cards", "order"):
            idxs = list(range(len(keys)))
            rank = {"T001": 0, "T1355": 1}
            idxs.sort(key=lambda i: rank.get(
                _defn(e, d["options"][i]["cid"]), 99))
            n = d.get("max", d.get("min", 0))
            e.answer(sorted(idxs[:n]))
        elif "yes" in keys:
            e.answer([keys.index("yes" if may_yes else "no")])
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
    seen["played"] = played
    return seen


def _jashin_scenario(rules):
    return _build(rules,
                  {"deck": ["T001"] * 15},
                  {"hand": [JASHIN],
                   "mana": ["T874", "T872", "T005"] + ["T001"] * 5,
                   "graveyard": ["T001"] * 4 + ["T1355"],
                   "deck": ["T001"] * 15})


def test_registered_jashin_cip_and_delayed_return(rules):
    """登録済みジャシン帝: 墓地4枚を戻すと T1355 が
    出て、出たターンにプレイヤーを攻撃でき、
    ターン終わりに山札の下に置かれる。"""
    e = _jashin_scenario(rules)
    seen = _jashin_drive(e)
    assert seen["played"]
    assert seen.get("rush") is True
    deck = [_defn(e, c) for c in e.zlist("deck", 1)]
    assert deck[-1] == "T1355"


def test_registered_johnny_attack_destroys_blockers(rules):
    """登録済みジョニー: 場4＋マナ3＝合計7で攻撃すると、
    相手のブロッカーだけが破壊される。"""
    e = _build(rules,
               {"bz": [JOHNNY, "T408", "T408", "T408"],
                "mana": ["T408", "T408", "T408"],
                "deck": ["T001"] * 15},
               {"bz": ["T004", "T001"], "deck": ["T001"] * 15})
    attacked = {}
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and not attacked \
                and f"attack:{JOHNNY}:player" in keys:
            e.answer([keys.index(f"attack:{JOHNNY}:player")])
            attacked["yes"] = True
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "yes" in keys:
            e.answer([keys.index("no") if "no" in keys
                      else keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and kind == "main":
            break
    assert attacked.get("yes")
    assert any(_defn(e, c) == "T004"
               for c in e.zlist("graveyard", 1))
    assert any(_defn(e, c) == "T001" for c in e.zlist("bz", 1))
