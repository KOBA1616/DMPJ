"""語彙パイロット第522弾（cards 側）:
enters_replacement（出場の置換その2、pure 2件）を
1件解消する。

- dmex18-043 U・S・A・BRELLA（alias dmrp13-041。
  独立 rejects 行なし）を登録
- dmex18-009 次世代龍覇 グラッサ＆タレットは
  差し戻し: 置換部分は T1399 の型で表せるが、
  第3能力「破壊された時、超次元ゾーンから
  ウエポンを出す（装備）」にウエポン／装備の
  語彙が無い（dragheart_equip 家族が未解消）

形は tests/test_vocab_pilot522.py 参照
（when の not_from を第522弾で追加）。

ラウンド556で登録（新規登録1件・alias
畳み込み0件・差し戻し1件・stale 0件。
converted 10,562→10,563 / rejects
1,737→1,736）。enters_replacement は残り1件
（dmex18-009）。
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
GAP = "enters_replacement"
CARD = "dmex18-043"
ALIASES = ["dmrp13-041"]
RETURNED = "dmex18-009"

FORM = {
    "id": CARD, "name": "U・S・A・BRELLA",
    "types": ["creature"], "civs": ["fire"], "cost": 3,
    "power": 4000, "races": ["ビートジョッキー", "チームボンバー"],
    "mana": 1,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "bz", "not_from": "hand",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"],
                                         "cost_le": 4}}},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "graveyard", "reason": "put"}]},
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_chosen",
              "other": {"types": ["spell"], "cost_le": 4}}]}},
    ],
    "text": ("相手のコスト４以下のクリーチャーが、手札以外のどこからでも出る時、"
             "相手はかわりにそのクリーチャーを墓地に置く。\n"
             "コスト４以下の呪文の効果によって、相手がクリーチャーを選ぶ時、"
             "このクリーチャーは選べない。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_brella_registered():
    a = find(CONVERTED, CARD)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == FORM
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == ALIASES
    rows = _reject_rows()
    assert all(r["id"] != CARD for r in rows)


def test_grassa_returned():
    """グラッサ＆タレットは差し戻し（ウエポン能力が
    表せない）。rejects に家族の残りとして残る。"""
    assert find(CONVERTED, RETURNED) is None
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == [RETURNED]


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


def _drive(e, plan, limit=600):
    for _ in range(limit):
        if plan.get("stop") and plan["stop"](e):
            return
        if e.s.result is not None:
            return
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and plan.get("play") \
                and f"play:{plan['play']}" in keys:
            e.answer([keys.index(f"play:{plan['play']}")])
        elif kind == "choose_replacement":
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("replace:")), None)
            e.answer([hit] if hit is not None else [0])
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if plan.get("put")
                        and e.s.cards[o["cid"]].defn == plan["put"]), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def test_real_brella_replaces_revive():
    """実カード: 相手が墓地から出したコスト4以下は
    かわりに墓地に置かれる。"""
    e = scenario.build(R, {
        "p0": {"bz": [CARD], "shield": ["T001"],
               "deck": ["T001"] * 8},
        "p1": {"hand": ["T539"], "graveyard": ["T001"],
               "mana": ["T001", "T001"], "shield": ["T001"] * 3},
        "seed": 556})
    _drive(e, {"play": "T539", "put": "T001",
               "stop": lambda e: e.s.turn >= 3})
    assert _zone_has(e, "graveyard", 1, "T001")
    assert not _zone_has(e, "bz", 1, "T001")


def test_real_brella_hand_put_not_replaced():
    """実カード: 手札から出す分は置換されない。"""
    e = scenario.build(R, {
        "p0": {"bz": [CARD], "shield": ["T001"],
               "deck": ["T001"] * 8},
        "p1": {"hand": ["T102", "T004"],
               "mana": ["T706", "T001", "T001"],
               "shield": ["T001"] * 3},
        "seed": 557})
    _drive(e, {"play": "T102", "put": "T004",
               "stop": lambda e: _zone_has(e, "bz", 1, "T004")})
    assert _zone_has(e, "bz", 1, "T004")
