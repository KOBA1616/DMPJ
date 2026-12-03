"""語彙パイロット第520弾（cards 側）:
entering_replacement（出場の置換、pure 2件）を解消する。

- dm25sd1-013 ルピア炎鬼（alias
  dm22ex2-047 / dm24ex1-068。いずれも
  独立 rejects 行なし）を登録
- dm24rp3-012 ベイビーポンの助は、正本
  dm26rp3-t001 が既に登録済み（kind:
  replace の等価形。コスト条件は subject
  フィルタの cost_ge 式で表現）のため、
  alias 畳み込みとして rejects 行を除去
  （新規登録には数えない）

形は tests/test_vocab_pilot520.py 参照
（新規語彙なし。kind: replace + when の
not_reason: summon / if の sum count）。

ラウンド554で登録（新規登録1件・
alias 畳み込み1件・差し戻し0件・stale
0件。converted 10,559→10,560 / rejects
1,741→1,739）。entering_replacement は解消。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = full_rules()
GAP = "entering_replacement"
CARD = "dm25sd1-013"
ALIASES = ["dm22ex2-047", "dm24ex1-068"]
BABY = "dm24rp3-012"
BABY_CANON = "dm26rp3-t001"

FORM = {
    "id": CARD, "name": "ルピア炎鬼",
    "types": ["creature"], "civs": ["darkness", "fire"], "cost": 3,
    "power": 5000, "races": ["ファイアー・バード", "デモニオ"],
    "mana": 1,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "bz", "not_reason": "summon",
                  "subject": {"filter": {"types": ["creature"]}}},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "graveyard", "reason": "put"}]},
    ],
    "text": "プレイヤーが召喚以外の方法でクリーチャーを出す時、その持ち主はかわりにそのクリーチャーを墓地に置く。",
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
    a = find(CONVERTED, CARD)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == FORM
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == ALIASES


def test_babypon_alias_folded():
    """ベイビーポンの助は正本が登録済みで、
    alias として畳み込まれた（単独エントリは無い）。"""
    assert canon_id(BABY) == BABY_CANON
    assert find(CONVERTED, BABY_CANON) is not None
    rows = _reject_rows()
    assert all(r["id"] != BABY for r in rows)


def test_identity_not_stale():
    assert canon_id(CARD) == CARD
    assert aliases_for(FORM["name"], CARD) == ALIASES


def test_not_registered_anywhere_else():
    for f in ("data/cards/real.yaml",
              "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml",
              "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), CARD) is None, f
    assert find(str(PROTO), CARD) is None


def _zone_has(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn
               and (zone != "bz" or e.s.cards[c].controller == p)
               for c in e.zlist(zone, p))


def _drive(e, play, put, stop, limit=600):
    for _ in range(limit):
        if stop(e):
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
        elif kind == "choose_replacement":
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("replace:")), None)
            e.answer([hit] if hit is not None else [0])
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == put), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def test_real_lupia_replaces_put():
    """実カード: 効果で出すクリーチャーは
    かわりに墓地に置かれる。"""
    e = scenario.build(R, {
        "p0": {"bz": [CARD], "hand": ["T102", "T001"],
               "mana": ["T706", "T001", "T001"], "shield": ["T001"],
               "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": 520})
    _drive(e, "T102", "T001",
           lambda e: _zone_has(e, "graveyard", 0, "T001"))
    assert _zone_has(e, "graveyard", 0, "T001")
    assert not _zone_has(e, "bz", 0, "T001")


def test_real_lupia_summon_not_replaced():
    """実カード: 通常召喚は置換されない。"""
    e = scenario.build(R, {
        "p0": {"bz": [CARD], "hand": ["T001"],
               "mana": ["T001", "T001"], "shield": ["T001"],
               "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": 521})
    _drive(e, "T001", None,
           lambda e: _zone_has(e, "bz", 0, "T001"))
    assert _zone_has(e, "bz", 0, "T001")
    assert not _zone_has(e, "graveyard", 0, "T001")
