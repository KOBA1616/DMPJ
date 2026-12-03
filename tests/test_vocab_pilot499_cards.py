"""語彙パイロット第499弾（cards 側）:
battle_win_power_difference（バトルに勝った時、
負けたクリーチャーよりパワーが4000以上
大きければ、相手のシールドを1枚ブレイク
する、pure 2件全件）
— 対象:
- dm35-013 黒神龍ギザバッカル
  （proto T1358 型、alias 無し）
- dm35-019 ぶちかまし・ギザスマッシュ
  （proto T1359 型、alias 無し）

形は tests/test_vocab_pilot499.py の
FORM 群参照（ドリフト: battle_win 誘発＋
power_of の event.opponent 参照＋
delayed_trigger のターン監視。追加語彙・
エンジン変更なし）。

ラウンド533で登録（新規登録2件・alias
畳み込み0件・stale クリーンアップ0件・
差し戻し0。converted 10,524→10,526 /
rejects 1,777→1,775）。
battle_win_power_difference は完全解消。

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
from tests.test_vocab_pilot499 import FORMS, _build, _drive_attack, _shields, _tap_all  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "battle_win_power_difference"
GIZA = "dm35-013"
SMASH = "dm35-019"
ALIASES = {GIZA: [], SMASH: []}
PROTO_OF = {GIZA: "T1358", SMASH: "T1359"}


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
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []  # pure は完全解消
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


def test_not_registered_anywhere_else():
    for tid in (GIZA, SMASH):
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
                  "mana", "text", "keywords", "abilities", "spell"):
            if k in form:
                assert proto[k] == form[k], k


def test_official_row_consistency():
    for tid in (GIZA, SMASH):
        off = _official(tid, "35.jsonl")
        form = FORMS[tid]
        assert off["name"] == form["name"]
        assert int(off["cost"]) == form["cost"]
        assert off["text"] == form["text"]
        if form.get("power"):
            assert int(str(off["power"]).rstrip("+")) == form["power"]
            assert off["race"].split("/") == form["races"]


# ---------- 登録カード実挙動 ----------

@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_registered_giza_breaks_on_exact_4000_diff(rules):
    """登録済みギザバッカル: パワー5000に勝つと
    差ちょうど4000で相手のシールドを1枚
    ブレイクする。"""
    e = _build(rules,
               {"bz": [GIZA], "deck": ["T001"] * 15},
               {"bz": ["T068"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T068")
    before = _shields(e, 1)
    attacked = _drive_attack(e, GIZA, "T068",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert _shields(e, 1) == before - 1


def test_registered_smash_breaks_with_power_bonus(rules):
    """登録済みギザスマッシュ: 唱えた後、+2000
    されたパワー3000がパワー1000に勝つと差4000で
    ブレイクする。"""
    e = _build(rules,
               {"hand": [SMASH], "mana": ["T001"] * 3,
                "bz": ["T004"], "deck": ["T001"] * 15},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T008")
    before = _shields(e, 1)
    played = {}
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and f"play:{SMASH}" in keys \
                and not played:
            e.answer([keys.index(f"play:{SMASH}")])
            played["yes"] = True
        elif kind == "attack":
            break
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert played.get("yes")
    attacked = _drive_attack(e, "T004", "T008",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert _shields(e, 1) == before - 1
