"""第524弾の実カード parse テスト: name_restriction 家族2件。

- dmex15-b024 「殺した人間の名くらい、おぼえているよ!!」
  （partial の骨格＋不足していた spell を T1402 と同形で構築）
- dmrp21-032 シャッフの海幻（partial の骨格＋誘発を T1403 と
  同形に再構成。partial の text は「シンカライズ」だけの
  切り詰めだったため、公式行の全文に差し替えた）

登録形は FORM_B024 / FORM_SHUF と一致すること（source を除く）。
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

B024 = "dmex15-b024"
SHUF = "dmrp21-032"
R = full_rules()

_NAME_FILTER = {"types": ["creature"],
                "name": {"name_of": {"ref": "t"}}}

FORM_B024 = {
    "id": B024,
    "name": "「殺した人間の名くらい、おぼえているよ!!」",
    "types": ["spell"], "civs": ["darkness"], "cost": 7, "mana": 1,
    "keywords": ["s_trigger"],
    "text": "S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい）\n相手のクリーチャーを１体破壊する。次の自分のターンのはじめまで、相手はそれと同じ名前のクリーチャーを出せず、同じ名前のクリーチャーで攻撃もブロックもできない。",
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "t"},
        {"op": "destroy", "select": {"ref": "t"}},
        {"op": "modify",
         "select": {"zone": ["hand", "deck", "graveyard", "mana"],
                    "owner": "opp", "filter": _NAME_FILTER,
                    "count": "all"},
         "mod": {"deny": ["summon", "enter_bz"]},
         "duration": "until_next_own_turn_start", "dynamic": True},
        {"op": "modify",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": _NAME_FILTER, "count": "all"},
         "mod": {"deny": ["attack_player", "attack_creature", "block"]},
         "duration": "until_next_own_turn_start", "dynamic": True},
    ],
}

_BOUNCED_FILTER = {"types": ["creature"],
                   "name": {"name_of": {"ref": "bounced"}}}

FORM_SHUF = {
    "id": SHUF, "name": "シャッフの海幻",
    "types": ["tamaseed"], "civs": ["water"], "cost": 3, "mana": 1,
    "races": ["マジック・コマンド", "レクスターズ"],
    "keywords": ["shinka_rise"],
    "text": "シンカライズ：このタマシードがクリーチャーであるかのように、この上に進化クリーチャーを置いてもよい。\nこのタマシードが出た時、相手のクリーチャーを１体選び、持ち主の手札に戻す。それが多色クリーチャーなら、次の自分のターンのはじめまで、相手は戻したクリーチャーと同じ名前のクリーチャーを出せない。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1},
              "as": "t"},
             {"op": "move", "select": {"ref": "t"}, "to": "hand",
              "reason": "return", "as": "bounced"},
             {"op": "if",
              "cond": {"exists": {"ref": "bounced",
                                  "filter": {"multicolor": True}}},
              "then": [
                  {"op": "modify",
                   "select": {"zone": ["hand", "deck", "graveyard",
                                       "mana"],
                              "owner": "opp",
                              "filter": _BOUNCED_FILTER,
                              "count": "all"},
                   "mod": {"deny": ["summon", "enter_bz"]},
                   "duration": "until_next_own_turn_start",
                   "dynamic": True}]},
         ]},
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
    for cid, form in ((B024, FORM_B024), (SHUF, FORM_SHUF)):
        assert cid not in rej_ids
        a = _registered(cid)
        assert (a.get("source") or {}).get("aliases") is None
        assert {k: v for k, v in a.items() if k != "source"} == form


def test_not_registered_anywhere_else():
    from dmsim.cards import cardstore
    for f in ("real.yaml", "real_vocab.yaml", "real_zone.yaml",
              "real_akashic.yaml", "proto.yaml"):
        ids = {c["id"] for c in cardstore.read(ROOT / "data/cards" / f)}
        assert B024 not in ids and SHUF not in ids, f


def test_parse_converted_forms():
    for form in (FORM_B024, FORM_SHUF):
        parse_card(form, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _drive(e, cast=None, choose_defn=None, attack_with=None, stop=None,
           log=None):
    for _ in range(1500):
        if stop and stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if log is not None:
            log.append((e.s.turn, pl, kind, list(keys)))
        if kind == "main" and cast and pl == cast[0] \
                and f"play:{cast[1]}" in keys:
            e.answer([keys.index(f"play:{cast[1]}")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "attack" and attack_with \
                and f"attack:{attack_with}:player" in keys:
            e.answer([keys.index(f"attack:{attack_with}:player")])
        elif kind == "block":
            idx = next((i for i, k in enumerate(keys)
                        if "no_block" in k or k == "pass"), None)
            e.answer([idx] if idx is not None else [0])
        elif choose_defn and kind not in ("main", "charge", "attack",
                                          "block", "pay_mana"):
            hit = [i for i, k in enumerate(keys) if choose_defn in k]
            if hit:
                e.answer([hit[0]])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def test_real_spell_lockdown():
    """実カード呪文: 破壊した T004 と同名は出せず・攻撃できず・
    ブロックできない。期限切れ後は戻る。"""
    e = scenario.build(R, {
        "p0": {"hand": [B024], "mana": ["T008"] * 7, "bz": ["T142"]},
        "p1": {"bz": ["T004", "T004"], "hand": ["T004", "T339"],
               "mana": ["T339"] * 3, "shield": ["T001"] * 3},
        "filler": "T001", "seed": 524})
    log = []
    _drive(e, cast=(0, B024), choose_defn="T004", attack_with="T142",
           stop=lambda e: any(t == 2 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    assert len([c for c in e.zlist("graveyard", 1)
                if e.s.cards[c].defn == "T004"]) == 1
    assert len([c for c in e.bz_tops(1)
                if e.s.cards[c].defn == "T004"]) == 1
    ces = [ce for ce in e.s.continuous if ce.get("filter")]
    assert ces and all(
        ce["filter"]["filter"]["name"] == "迎撃の盾兵" for ce in ces)
    assert not [1 for t, pl, k, _ in log if k == "block" and t == 1]
    main2 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 2]
    assert main2 and all("play:T004" not in ks for ks in main2)
    _drive(e, cast=(0, B024), choose_defn="T004", attack_with="T142",
           stop=lambda e: any(t >= 4 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    main4 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 4]
    assert main4 and any("play:T004" in ks for ks in main4)


def test_real_tamaseed_multicolor_lockdown():
    """実カードタマシード: 多色 T030 を戻すと同名が出せなくなる。"""
    e = scenario.build(R, {
        "p0": {"hand": [SHUF], "mana": ["T079"] * 3},
        "p1": {"bz": ["T030"], "mana": ["T339", "T487", "T001"]},
        "filler": "T001", "seed": 525})
    log = []
    _drive(e, cast=(0, SHUF), choose_defn="T030",
           stop=lambda e: any(t >= 4 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    assert any(e.s.cards[c].defn == "T030"
               for c in e.zlist("hand", 1))
    main2 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 2]
    assert main2 and all("play:T030" not in ks for ks in main2)
    main4 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 4]
    assert main4 and any("play:T030" in ks for ks in main4)


def test_real_tamaseed_singlecolor_no_lockdown():
    """実カードタマシード: 単色 T001 を戻しても制限は付かない。"""
    e = scenario.build(R, {
        "p0": {"hand": [SHUF], "mana": ["T079"] * 3},
        "p1": {"bz": ["T001"], "mana": ["T001", "T001"]},
        "filler": "T001", "seed": 526})
    log = []
    _drive(e, cast=(0, SHUF), choose_defn="T001",
           stop=lambda e: any(t == 2 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("hand", 1))
    main2 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 2]
    assert main2 and any("play:T001" in ks for ks in main2)
