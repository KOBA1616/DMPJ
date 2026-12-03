"""第525弾の実カード parse テスト: grant_sasageru 家族2件。

- dm26rp3-051 邪鬼 コオニ-4（partial の骨格＋鬼タイム常在を
  T1404 と同形で追加）
- dm23bd1-se010 星魂接続 パーフェクト・ワールド（partial の
  骨格＋誘発と付与常在を T1405 と同形で構築）

登録形は FORM_KOONI / FORM_PERFECT と一致すること（source を除く）。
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

KOONI = "dm26rp3-051"
PERFECT = "dm23bd1-se010"
R = full_rules()

FORM_KOONI = {
    "id": KOONI, "name": "邪鬼 コオニ-4",
    "types": ["creature"], "civs": ["darkness", "fire"], "cost": 2,
    "power": 2000, "races": ["デモニオ", "ディスタス", "鬼札王国"],
    "mana": 1,
    "text": "スレイヤー（このクリーチャーがバトルする時、バトルの後、相手クリーチャーを破壊する）\n自分のターンの終わりに、自分のシールドを１つ手札に加える。その「S・トリガー」は使えない。\n鬼タイム ：自分と相手のシールドが合計６つ以下なら、このクリーチャーに「ササゲール４」を与える。（自分のディスペクター・クリーチャーの召喚コストを４少なくしてもよい。そうしたら、このエレメントを破壊する。ただしコストは０以下にならない）",
    "abilities": [
        {"kind": "trigger", "when": {"event": "turn_end", "player": "you"},
         "effect": [
             {"op": "move",
              "select": {"zone": "shield", "owner": "you", "count": 1},
              "to": "hand", "reason": "break"}]},
        {"kind": "static",
         "if": {"cmp": [{"sum": [{"count": {"zone": "shield", "owner": "you"}},
                                  {"count": {"zone": "shield", "owner": "opp"}}]},
                         "<=", 6]},
         "affects": "self", "mod": {"sac_reduce": 4}},
    ],
    "keywords": ["slayer"],
}

FORM_PERFECT = {
    "id": PERFECT, "name": "星魂接続 パーフェクト・ワールド",
    "types": ["creature"], "civs": ["light", "darkness", "nature"],
    "cost": 7, "power": 11000,
    "races": ["ディスペクター", "ワールド・コマンド・ドラゴン", "ディスタス"],
    "mana": 1,
    "text": "EXライフ（このクリーチャーを出す時、自分の山札の上から１枚目をシールド化する。このクリーチャーが離れる時、かわりにそのシールドを墓地に置く）\nW・ブレイカー\nカードが自分のシールドゾーンから墓地に置かれた時、それが自分のマナゾーンの枚数以下のコストを持つディスタスまたはディスペクターなら、出す。そうでなければ、手札に加える。\n自分の他のクリーチャーすべてに「ササゲール２」を与える。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "from": "shield", "to": "graveyard",
                  "subject": {"owner": "you"}},
         "effect": [
             {"op": "if",
              "cond": {"exists": {"ref": "event.subject",
                                  "filter": {
                                      "any_of": [{"races": ["ディスペクター"]},
                                                  {"races": ["ディスタス"]}],
                                      "cost_le": {"count": {"zone": "mana",
                                                            "owner": "you"}}}}},
              "then": [{"op": "move", "select": {"ref": "event.subject"},
                        "to": "bz", "reason": "put"}],
              "else": [{"op": "move", "select": {"ref": "event.subject"},
                        "to": "hand", "reason": "return"}]}]},
        {"kind": "static",
         "affects": {"owner": "you", "filter": {"types": ["creature"]},
                     "other": True},
         "mod": {"sac_reduce": 2}},
    ],
    "keywords": ["ex_life", "double_breaker"],
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_family_resolved():
    import json
    rej_ids = {json.loads(l)["id"]
               for l in REJ.read_text(encoding="utf-8").splitlines()}
    for cid, form in ((KOONI, FORM_KOONI), (PERFECT, FORM_PERFECT)):
        assert cid not in rej_ids
        a = _registered(cid)
        assert {k: v for k, v in a.items() if k != "source"} == form


def test_parse_converted_forms():
    for form in (FORM_KOONI, FORM_PERFECT):
        parse_card(form, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _drive(e, play=None, sac=None, attack=None, stop=None):
    for _ in range(600):
        if stop and stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if kind == "main" and play and pl == play[0] \
                and f"play:{play[1]}" in keys:
            e.answer([keys.index(f"play:{play[1]}")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "choose_cards" and sac \
                and any(sac in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys) if sac in k)])
        elif kind == "attack" and attack \
                and f"attack:{attack}:player" in keys:
            e.answer([keys.index(f"attack:{attack}:player")])
        elif kind == "block":
            idx = next((i for i, k in enumerate(keys)
                        if "no_block" in k or k == "pass"), None)
            e.answer([idx] if idx is not None else [0])
        elif kind == "yes_no" and play and "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def test_real_kooni_sac(rules=None):
    """実カード: 鬼タイム成立時、コオニ-4 を生贄に T1014 を
    マナ4で召喚できる。"""
    e = scenario.build(R, {
        "p0": {"bz": [KOONI], "hand": ["T1014"],
               "mana": ["T003", "T277", "T001", "T002"],
               "shield": ["T001"] * 3},
        "p1": {"shield": ["T001"] * 3},
        "filler": "T001", "seed": 525})
    _drive(e, play=(0, "T1014"), sac=KOONI,
           stop=lambda e: _in_zone(e, "bz", 0, "T1014"))
    assert _in_zone(e, "bz", 0, "T1014")
    assert _in_zone(e, "graveyard", 0, KOONI)


def test_real_perfect_grant_and_trigger():
    """実カード: 付与で T001 が生贄になり、シールド→墓地の
    ディスタス T1308 が場に出る。"""
    mana = ["T003", "T277", "T001", "T002", "T009", "T005"]
    e = scenario.build(R, {
        "p0": {"bz": [PERFECT, "T001"], "hand": ["T1014"], "mana": mana},
        "p1": {"bz": ["T001"]},
        "filler": "T001", "seed": 528})
    _drive(e, play=(0, "T1014"), sac="T001",
           stop=lambda e: _in_zone(e, "bz", 0, "T1014"))
    assert _in_zone(e, "graveyard", 0, "T001")
    e = scenario.build(R, {
        "p0": {"bz": [PERFECT], "shield": ["T1308"],
               "mana": ["T001"] * 3},
        "p1": {"bz": ["T177"], "shield": ["T001"] * 3},
        "filler": "T001", "seed": 531})
    _drive(e, attack="T177",
           stop=lambda e: _in_zone(e, "bz", 0, "T1308"))
    assert _in_zone(e, "bz", 0, "T1308")
