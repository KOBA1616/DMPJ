"""語彙パイロット第523弾（cards 側）:
player_attack_protection（「自分は相手のパワーX以下の
クリーチャーに攻撃されない」、pure 2件）を解消する。

- dmrp21-7a バラギアラ-MAX（partial の骨格＋バトル勝利時の
  保護。alias dmrp21-9b / dmrp21-s7 は partial の
  source.aliases に既存、いずれも独立 rejects 行なし）
- dm23rp1-2b 首領竜 ゴルファンタジスタ（partial 無し、
  公式行から全面構築。alias dm23rp1-2s / dm23rp1-or2 は
  submit 時に自動付与、いずれも独立 rejects 行なし）

形は tests/test_vocab_pilot523.py 参照（dynamic modify の
deny attack_player＋範囲フィルタの式畳み込み）。

ラウンド557で登録（新規登録2件・alias 畳み込み0件・
差し戻し0件・stale 0件。converted 10,563→10,565 /
rejects 1,736→1,734）。player_attack_protection は解消。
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
GAP = "player_attack_protection"
BARA = "dmrp21-7a"
GOLF = "dm23rp1-2b"
BARA_ALIASES = ["dmrp21-9b", "dmrp21-s7"]
GOLF_ALIASES = ["dm23rp1-2s", "dm23rp1-or2"]

PROTECT_BARA = {
    "kind": "trigger",
    "when": {"event": "battle_win", "subject": "self"},
    "effect": [
        {"op": "modify",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"], "power_le": 6000},
                    "count": "all"},
         "mod": {"deny": ["attack_player"]},
         "duration": "until_next_own_turn_start",
         "dynamic": True}],
}

FORM_BARA = {
    "id": BARA, "name": "バラギアラ-MAX",
    "types": ["creature", "evolution"], "civs": ["nature"],
    "cost": 9, "power": 17000,
    "races": ["マスター・ハザード", "グランセクト", "レクスターズ"],
    "mana": 1, "s_max": True,
    "text": ("S-MAX進化：自分がゲームに負ける時、かわりにこのクリーチャーを破壊するか、"
             "自分の手札から《バラギアラ-MAX》を１枚捨てる。（このクリーチャーは進化元を必要としない。"
             "自分のS-MAX進化クリーチャーが２体以上あれば、そのうちの１体を残し、残りをすべて手札に戻す）\n"
             "マッハファイター\nT・ブレイカー\n"
             "このクリーチャーが出た時、自分の山札の上から３枚まで、タップしてマナゾーンに置く。"
             "その後、それと同じ枚数のカードを自分のマナゾーンから手札に戻す。\n"
             "このクリーチャーがバトルに勝った時、次の自分のターンのはじめまで、"
             "自分は相手のパワー6000以下のクリーチャーに攻撃されない。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"ref": "self"},
              "mod": {"allow": [
                  {"action": "attack_creature",
                   "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "replace", "optional": True,
         "when": {"event": "lose"},
         "instead": [
             {"op": "if",
              "cond": {"exists": {"zone": "hand", "owner": "you",
                                  "filter": {"name": "バラギアラ-MAX"}}},
              "then": [
                  {"op": "modal",
                   "modes": [
                       [{"op": "move",
                         "select": {"ref": "self", "count": 1},
                         "to": "graveyard", "reason": "destroy"}],
                       [{"op": "discard",
                         "select": {"zone": "hand", "owner": "you",
                                    "chooser": "you",
                                    "filter": {"name": "バラギアラ-MAX"},
                                    "count": 1}}]]}],
              "else": [
                  {"op": "move",
                   "select": {"ref": "self", "count": 1},
                   "to": "graveyard", "reason": "destroy"}]}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 3,
                         "count": 3, "up_to": True},
              "as": "m"},
             {"op": "mana_put",
              "select": {"ref": "m", "count": "all"}},
             {"op": "tap",
              "select": {"ref": "m", "count": "all"}},
             {"op": "move",
              "select": {"zone": "mana", "owner": "you",
                         "count": {"count": {"ref": "m"}}},
              "to": "hand", "reason": "return"}]},
        PROTECT_BARA,
    ],
    "keywords": ["triple_breaker"],
}

FORM_GOLF = {
    "id": GOLF, "name": "首領竜 ゴルファンタジスタ",
    "types": ["creature"], "civs": ["nature"], "cost": 8,
    "power": 25000, "races": ["ジャイアント・ドラゴン"],
    "mana": 1,
    "keywords": ["world_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "self"}}, -1]}},
                         "count": "all"},
              "mod": {"deny": ["attack_player"]},
              "duration": "until_next_own_turn_start",
              "dynamic": True}]},
        {"kind": "trigger",
         "when": {"event": "block", "attacker": "self"},
         "effect": [{"op": "break", "count": 3}]},
        {"kind": "replace", "optional": True,
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "instead": [
             {"op": "move",
              "select": {"zone": "mana", "owner": "you", "count": 4},
              "to": "graveyard", "reason": "put"}]},
    ],
    "text": ("ワールド・ブレイカー\n"
             "このクリーチャーが出た時、次の自分のターンのはじめまで、"
             "自分はこのクリーチャーよりパワーが小さいクリーチャーに攻撃されない。\n"
             "このクリーチャーがブロックされた時、このクリーチャーは相手のシールドを３つブレイクする。\n"
             "このクリーチャーが離れる時、かわりにカードを４枚、自分のマナゾーンから墓地に置いてもよい。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
    for card, form, aliases in ((BARA, FORM_BARA, BARA_ALIASES),
                                (GOLF, FORM_GOLF, GOLF_ALIASES)):
        a = find(CONVERTED, card)
        assert a is not None
        assert {k: v for k, v in a.items() if k != "source"} == form
        assert not (a.get("source") or {}).get("unsupported")
        assert ((a.get("source") or {}).get("aliases") or []) == aliases


def test_identity_not_stale():
    assert canon_id(BARA) == BARA
    assert canon_id(GOLF) == GOLF
    assert aliases_for(FORM_BARA["name"], BARA) == BARA_ALIASES
    assert aliases_for(FORM_GOLF["name"], GOLF) == GOLF_ALIASES


def test_not_registered_anywhere_else():
    for card in (BARA, GOLF):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), card) is None, f
        assert find(str(PROTO), card) is None


def _keys(d):
    return [o["key"] for o in d["options"]]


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
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if kind == "attack":
            seen.setdefault("attack_options", []).append((pl, list(keys)))
        if kind == "main" and plan.get("play") \
                and pl == plan.get("play_player", 0) \
                and f"play:{plan['play']}" in keys:
            e.answer([keys.index(f"play:{plan['play']}")])
        elif kind == "attack" and plan.get("attacks", {}).get(pl) in keys:
            e.answer([keys.index(plan["attacks"][pl])])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            hit = next((i for i, k in enumerate(keys)
                        if plan.get("block")
                        and (k.startswith(f"block:{plan['block']}")
                             or k.startswith(f"bz:{plan['block']}"))), None)
            if hit is not None:
                e.answer([hit])
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if plan.get("pick")
                        and e.s.cards[o["cid"]].defn == plan["pick"]), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "choose_replacement":
            if plan.get("replace"):
                hit = next((i for i, k in enumerate(keys)
                            if k.startswith("replace:")), None)
                e.answer([hit] if hit is not None else [0])
            elif "decline" in keys:
                e.answer([keys.index("decline")])
            else:
                e.answer([0])
        elif kind == "yes_no":
            want = "yes" if plan.get("yes") else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def test_real_golf_cip_protection():
    """実カード: 出た時、パワー25000未満の相手クリーチャーは
    プレイヤーを攻撃できない（13000の T142 でも不可）。
    保護中は相手の攻撃決定自体が提示されない（選択肢が
    pass だけになるため）ことと、閾値が 24999 に畳まれる
    こと、期限切れ後は攻撃できることを見る。"""
    e = scenario.build(R, {
        "p0": {"hand": [GOLF], "mana": ["T001"] * 8},
        "p1": {"bz": ["T142", "T774"]},
        "filler": "T001", "seed": 557})
    seen = []
    ce_at_turn2 = []
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if e.s.turn == 2 and kind == "charge":
            ce_at_turn2.extend(
                ce for ce in e.s.continuous
                if ce.get("filter")
                and ce["mod"].get("deny") == ["attack_player"])
        if kind == "attack":
            seen.append((e.s.turn, pl, list(keys)))
            if pl == 1 and e.s.turn >= 4:
                break
        if kind == "main" and pl == 0 and f"play:{GOLF}" in keys:
            e.answer([keys.index(f"play:{GOLF}")])
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert len(ce_at_turn2) == 1
    assert ce_at_turn2[0]["filter"]["filter"]["power_le"] == 24999
    # 保護中（turn 2）は相手の攻撃決定が一度も提示されない
    assert not [1 for t, pl, _ in seen if pl == 1 and t == 2]
    # 期限切れ後（turn 4）は両方とも攻撃できる
    last = [ks for t, pl, ks in seen if pl == 1][-1]
    assert "attack:T142:player" in last
    assert "attack:T774:player" in last


def test_real_golf_blocked_breaks_three():
    """実カード: ブロックされた時、相手のシールドを3つブレイクする。"""
    e = scenario.build(R, {
        "p0": {"bz": [GOLF]},
        "p1": {"bz": ["T004"], "shield": ["T001"] * 5},
        "filler": "T001", "seed": 558})
    plan = {"attacks": {0: f"attack:{GOLF}:player"}, "block": "T004"}
    _drive(e, plan, stop=lambda e: len(e.zlist("shield", 1)) == 2)
    assert len(e.zlist("shield", 1)) == 2


def test_real_golf_leave_replacement():
    """実カード: 破壊される代わりにマナ4枚を墓地に置くと離れない。"""
    e = scenario.build(R, {
        "p0": {"bz": [GOLF], "mana": ["T001"] * 4},
        "p1": {"hand": ["T710"], "mana": ["T277"]},
        "filler": "T001", "seed": 559})
    plan = {"play": "T710", "play_player": 1, "pick": GOLF,
            "replace": True}
    _drive(e, plan, stop=lambda e: len(e.zlist("graveyard", 0)) >= 4)
    assert any(e.s.cards[c].defn == GOLF for c in e.bz_tops(0))
    assert len(e.zlist("mana", 0)) == 0


def test_real_baragiara_battle_win_protection():
    """実カード: バトルに勝った後、パワー6000以下の相手は
    プレイヤーを攻撃できない（13000はできる）。"""
    e = scenario.build(R, {
        "p0": {"bz": [BARA]},
        "p1": {"bz": ["T004", "T068", "T142"],
               "shield": ["T001", "T001"]},
        "filler": "T001", "seed": 560})
    plan = {"attacks": {0: f"attack:{BARA}:player"}, "block": "T004"}
    _drive(e, plan, stop=lambda e: any(
        e.s.cards[c].defn == "T004" for c in e.zlist("graveyard", 1))
        and any(pl == 1 for pl, _ in plan["_seen"].get("attack_options", [])))
    keys = [ks for pl, ks in plan["_seen"]["attack_options"] if pl == 1][-1]
    assert "attack:T068:player" not in keys
    assert "attack:T142:player" in keys
