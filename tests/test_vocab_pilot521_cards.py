"""語彙パイロット第521弾（cards 側）:
win_condition（勝利条件の変更、pure 2件）を解消する。

- dmr13-006 傲慢の悪魔龍 スペルビア
  （static no_lose {player: opp}。第521弾で追加）
- dmex19-m23 ジョリー・ザ・ジョニー
  （alias dmrp01-m01 / promoy16-coro40th001。
  いずれも独立 rejects 行なし）

形は tests/test_vocab_pilot521.py 参照。

ラウンド555で登録（新規登録2件・alias
畳み込み0件・差し戻し0件・stale 0件。
converted 10,560→10,562 / rejects
1,739→1,737）。win_condition は解消。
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
GAP = "win_condition"
SPELLBIA = "dmr13-006"
JOHNNY = "dmex19-m23"
JOHNNY_ALIASES = ["dmrp01-m01", "promoy16-coro40th001"]

JOKERS5 = {"cmp": [{"sum": [
    {"count": {"zone": "bz", "owner": "you", "filter": {"race_has": "ジョーカーズ"}}},
    {"count": {"zone": "mana", "owner": "you", "filter": {"race_has": "ジョーカーズ"}}}]},
    ">=", 5]}

FORM_SPELLBIA = {
    "id": SPELLBIA, "name": "傲慢の悪魔龍 スペルビア",
    "types": ["creature"], "civs": ["darkness"], "cost": 6,
    "power": 15000, "races": ["デーモン・コマンド・ドラゴン"],
    "mana": 1,
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "static", "no_lose": {"player": "opp"}},
    ],
    "text": ("T・ブレイカー（このクリーチャーはシールドを３枚ブレイクする）"
             "自分はゲームに勝てず、相手はゲームに負けない。"),
}

FORM_JOHNNY = {
    "id": JOHNNY, "name": "ジョリー・ザ・ジョニー",
    "types": ["creature"], "civs": ["zero"], "cost": 7,
    "power": 10000, "races": ["ジョーカーズ"],
    "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "break", "subject": "self"},
         "if": {"exists": {"ref": "self", "filter": {"entered_this_turn": True}}},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1}}]},
        {"kind": "static", "affects": "self",
         "if": JOKERS5,
         "mod": {"deny": ["be_blocked"]}},
        {"kind": "trigger",
         "when": {"event": "attack_end", "subject": "self"},
         "if": {"all": [
             JOKERS5,
             {"cmp": [{"count": {"zone": "shield", "owner": "opp"}}, "==", 0]},
             {"cmp": [{"count": {"zone": "bz", "owner": "opp",
                                  "filter": {"types": ["creature"]}}}, "==", 0]},
         ]},
         "effect": [{"op": "win"}]},
    ],
    "text": ("スピードアタッカー\n"
             "マスター・W・ブレイカー（このクリーチャーはシールドを２つブレイクする。"
             "このクリーチャーが出たターン、各ブレイクの前に、相手のクリーチャーを１体破壊する）\n"
             "バトルゾーンまたはマナゾーンに自分のジョーカーズが５枚以上あれば、"
             "このクリーチャーはブロックされず、攻撃の後、相手のシールドもクリーチャーもなければ、"
             "自分はゲームに勝つ。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
    for card, form, aliases in ((SPELLBIA, FORM_SPELLBIA, []),
                                (JOHNNY, FORM_JOHNNY, JOHNNY_ALIASES)):
        a = find(CONVERTED, card)
        assert a is not None
        assert {k: v for k, v in a.items() if k != "source"} == form
        assert not (a.get("source") or {}).get("unsupported")
        assert ((a.get("source") or {}).get("aliases") or []) == aliases


def test_identity_not_stale():
    assert canon_id(SPELLBIA) == SPELLBIA
    assert canon_id(JOHNNY) == JOHNNY
    assert aliases_for(FORM_JOHNNY["name"], JOHNNY) == JOHNNY_ALIASES


def test_not_registered_anywhere_else():
    for card in (SPELLBIA, JOHNNY):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), card) is None, f
        assert find(str(PROTO), card) is None


def _drive(e, plan=None, limit=800, stop=None):
    plan = plan or {}
    seen = plan.setdefault("_seen", {})
    for _ in range(limit):
        if e.s.result is not None:
            return
        if stop is not None and stop(e):
            return
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        pl = d.get("player")
        if kind == "main" and plan.get("play") \
                and pl == plan.get("play_player", 0) \
                and f"play:{plan['play']}" in keys:
            e.answer([keys.index(f"play:{plan['play']}")])
        elif kind == "attack" and plan.get("attacks", {}).get(pl) in keys:
            e.answer([keys.index(plan["attacks"][pl])])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            seen["block_options"] = keys
            if plan.get("block") in keys:
                e.answer([keys.index(plan["block"])])
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_breaker":
            e.answer([max(range(len(keys)),
                          key=lambda i: int(keys[i].split(":")[1]))])
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if plan.get("pick")
                        and e.s.cards[o["cid"]].defn == plan["pick"]), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif kind == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif kind == "choose_replacement":
            e.answer([keys.index("decline")] if "decline" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def test_real_spellbia_saves_opponent_from_deck_out():
    """実カード: スペルビアがいる間、相手は山札切れで負けない。"""
    e = scenario.build(R, {
        "p0": {"bz": [SPELLBIA]},
        "p1": {"bz": ["T001"], "deck": []},
        "filler": "T001", "seed": 521, "deck_exact": [False, True]})
    _drive(e, limit=200, stop=lambda e: e.s.turn >= 5)
    assert e.s.result is None
    assert e.zlist("deck", 1) == []


def test_real_johnny_attack_end_win():
    """実カード: 攻撃の後、相手のシールドもクリーチャーも
    なければゲームに勝つ（reason: effect）。"""
    e = scenario.build(R, {
        "p0": {"bz": [JOHNNY], "mana": ["T1395"] * 4},
        "p1": {"bz": ["T004"], "shield": []},
        "filler": "T001", "seed": 522})
    _drive(e, {"attacks": {1: "attack:T004:player",
                           0: f"attack:{JOHNNY}:T004"}}, limit=400)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0
    assert e.s.result["reason"] == "effect"


def test_real_johnny_unblockable_with_five_jokers():
    """実カード: ジョーカーズ5枚以上でブロックされない
    （ブロック決定に block:T004 が現れず、シールドが割れる）。"""
    plan = {"attacks": {0: f"attack:{JOHNNY}:player"}, "block": "block:T004"}
    e = scenario.build(R, {
        "p0": {"bz": [JOHNNY], "mana": ["T1395"] * 4},
        "p1": {"bz": ["T004"], "shield": ["T001", "T001"]},
        "filler": "T001", "seed": 523})
    _drive(e, plan, limit=400,
           stop=lambda e: len(e.zlist("shield", 1)) == 0)
    assert len(e.zlist("shield", 1)) == 0
    assert "block:T004" not in plan["_seen"].get("block_options", [])
    assert e.s.result is None
