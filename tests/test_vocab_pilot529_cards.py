"""第529弾の実カード parse テスト: evolve_onto_self_from_hand 家族2件。

- dm25ex3-005 ウルの天宝（T1412 と同形。alias 2件:
  dm25rp4-013 / promoy25-082。登録時に pipeline が超魂X の
  付与キーワード blocker を keywords へ取り込むため、登録形の
  keywords は [s_trigger, shinka_rise, blocker] になる
  （partial の keywords と一致））
- dm26ex2-034 一王二命三眼槍の封（T1413 と同形）

登録形は FORM_URU / FORM_FUU と一致すること（source を除く）。
"""

import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules, find  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402

TABLES = load_tables()

ROOT = Path(__file__).resolve().parents[1]
CONV = ROOT / "data/cards/converted.yaml"
REJ = ROOT / "data/cards/raw/rejects.jsonl"

URU = "dm25ex3-005"
FUU = "dm26ex2-034"
NEO = "dm25rp2-054"        # ハイクリッド-A4（NEO、evolve_from 文明光）
ONI = "dmrp22-065"         # カマキリ変怪 ＜マンティス.鬼＞（デモニオ進化）
R = full_rules()

FORM_URU = {
    "id": URU, "name": "ウルの天宝",
    "types": ["tamaseed"], "civs": ["light"], "cost": 4,
    "races": ["エンジェル・コマンド", "フュージョナー"], "mana": 1,
    "keywords": ["s_trigger", "shinka_rise", "blocker"],
    "text": "S・トリガー\nシンカライズ\nこのタマシードが出た時、このタマシードから進化できるコスト６以下のNEOクリーチャーを１体、自分の手札からこの上に置いてもよい。\n超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\nブロッカー",
    "abilities": [
        {"kind": "static", "choukon": True, "affects": "self",
         "mod": {"grant": ["blocker"]}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "cost_le": 6, "neo": True,
                                         "evolves_from": "self"},
                              "count": 1},
                   "as": "p"},
                  {"op": "move",
                   "select": {"ref": "p", "count": "all"},
                   "to": "bz", "reason": "put", "stack_evo": True,
                   "evo_source": {"ref": "self"}}]}]},
    ],
}

FORM_FUU = {
    "id": FUU, "name": "一王二命三眼槍の封",
    "types": ["tamaseed"], "civs": ["darkness", "fire", "nature"],
    "cost": 5, "races": ["デモニオ", "鬼レクスターズ"], "mana": 1,
    "keywords": ["shinka_rise"],
    "text": "鬼エンド：クリーチャーが攻撃する時、シールドが１つもないプレイヤーがいて、自分のマナゾーンに火、闇、自然の各文明があれば、このタマシードを自分の手札からコストを支払わずに実行してもよい。\nシンカライズ（このタマシードがクリーチャーであるかのように、この上に進化クリーチャーを置いてもよい）\nこのタマシードが出た時、相手のクリーチャーを１体選び、破壊する。\n自分がゲームに負ける時、かわりにこのタマシードから進化できるコスト５以下のデモニオ・クリーチャーを１体、自分の手札からこの上に置いてもよい。",
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack", "subject": {"owner": "any"}},
         "if": {"all": [
             {"any": [
                 {"cmp": [{"count": {"zone": "shield", "owner": "you"}},
                          "==", 0]},
                 {"cmp": [{"count": {"zone": "shield", "owner": "opp"}},
                          "==", 0]}]},
             {"exists": {"zone": "mana", "owner": "you",
                         "filter": {"civs": ["darkness"]}}},
             {"exists": {"zone": "mana", "owner": "you",
                         "filter": {"civs": ["fire"]}}},
             {"exists": {"zone": "mana", "owner": "you",
                         "filter": {"civs": ["nature"]}}}]},
         "effect": [{"op": "play_free", "select": {"ref": "self"}}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1}}]},
        {"kind": "replace", "optional": True,
         "when": {"event": "lose"},
         "instead": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "race_has": "デモニオ", "cost_le": 5,
                                    "evolves_from": "self"},
                         "count": 1},
              "as": "p"},
             {"op": "move",
              "select": {"ref": "p", "count": "all"},
              "to": "bz", "reason": "put", "stack_evo": True,
              "evo_source": {"ref": "self"}}]},
    ],
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_family_resolved():
    import json
    rej_ids = {json.loads(l)["id"]
               for l in REJ.read_text(encoding="utf-8").splitlines()}
    for cid, form in ((URU, FORM_URU), (FUU, FORM_FUU)):
        assert cid not in rej_ids
        a = _registered(cid)
        assert {k: v for k, v in a.items() if k != "source"} == form
    assert _registered(URU)["source"].get("aliases") == [
        "dm25rp4-013", "promoy25-082"]
    assert not _registered(FUU)["source"].get("aliases")


def test_parse_converted_forms():
    for form in (FORM_URU, FORM_FUU):
        parse_card(form, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _drive(e, stop, play_defn=None):
    for _ in range(600):
        if stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        if kind == "main" and play_defn \
                and f"play:{play_defn}" in keys:
            e.answer([keys.index(f"play:{play_defn}")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
        elif kind not in ("main", "charge", "attack", "block",
                          "pay_mana"):
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def test_real_uru_stacks_real_neo_and_grants_blocker():
    e = scenario.build(R, {
        "p0": {"hand": [URU, NEO],
               "mana": ["T792", "T001", "T001", "T001"]},
        "p1": {},
        "filler": "T001", "seed": 550})
    _drive(e, stop=lambda e: _in_zone(e, "bz", 0, NEO), play_defn=URU)
    top = _cid(e, "bz", 0, NEO)
    under = [e.s.cards[c].defn for c in e.s.cards[top].under]
    assert under == [URU]
    # 超魂X で上の NEO にブロッカーが与えられる
    assert e.filter_match(top, {"keyword": "blocker"})


def test_real_fuu_lose_replace_evolves_and_survives():
    e = scenario.build(R, {
        "p0": {"bz": [FUU], "hand": [ONI], "shield": []},
        "p1": {"bz": ["T034"], "mana": ["T001"] * 3},
        "filler": "T002", "seed": 551})
    seen = []
    for _ in range(600):
        if _in_zone(e, "bz", 0, ONI):
            break
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        if d["kind"] == "lose_replace":
            seen.append(d)
            hit = next(i for i, k in enumerate(keys)
                       if k.startswith(f"lose_replace:{FUU}"))
            e.answer([hit])
        elif d["kind"] == "attack" and e.s.active == 1:
            atk = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:T034")), None)
            if atk is not None:
                e.answer([atk])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert seen, "lose_replace decision expected"
    top = _cid(e, "bz", 0, ONI)
    under = [e.s.cards[c].defn for c in e.s.cards[top].under]
    assert under == [FUU]
    assert e.s.result is None            # 敗北は置換された
