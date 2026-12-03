"""第526弾の実カード parse テスト: source_restriction 家族2件。

- dm39-022 滅炎の精霊イロハス（partial の骨格＋発生源制限を
  T1406 と同形で構築）
- dm36-s08 ディープ・パープルドラゴン（partial の骨格＋
  発生源制限とバウンス誘発を T1407 と同形で構築。「出す」は
  submit の reason 警告に従い move reason: put）

登録形は FORM_IROHAS / FORM_PURPLE と一致すること（source を除く）。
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

IROHAS = "dm39-022"
PURPLE = "dm36-s08"
R = full_rules()

FORM_IROHAS = {
    "id": IROHAS, "name": "滅炎の精霊イロハス",
    "types": ["creature"], "civs": ["light"], "cost": 4, "power": 2500,
    "races": ["エンジェル・コマンド"], "mana": 1,
    "text": "S・トリガー(このクリーチャーをシールドゾーンから手札に加える時、コストを支払わずにすぐ召喚してもよい)\nこのクリーチャーは、火のクリーチャーに攻撃されない。\n火の呪文の効果によって、相手がバトルゾーンにあるクリーチャーを選ぶ時、このクリーチャーを選ぶことはできない。",
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_attacked", "other": {"civs": ["fire"]}},
             {"action": "be_chosen",
              "other": {"types": ["spell"], "civs": ["fire"]}}]}},
    ],
    "keywords": ["s_trigger"],
}

FORM_PURPLE = {
    "id": PURPLE, "name": "ディープ・パープルドラゴン",
    "types": ["creature"], "civs": ["fire"], "cost": 7, "power": 6000,
    "races": ["アーマード・ドラゴン"], "mana": 1,
    "text": "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)\n水の呪文または水のクリーチャーの能力によって、相手がバトルゾーンにあるクリーチャーを選ぶ時、このクリーチャーを選ぶことはできない。\nこのクリーチャーまたは自分の他のクリーチャーがバトルゾーンから自分の手札に戻された時、自分の山札の上から１枚目を表向きにする。それが火のクリーチャーであれば、バトルゾーンに出してもよい。",
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"deny": [
             {"action": "be_chosen",
              "other": {"types": ["spell", "creature"],
                        "civs": ["water"]}}]}},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "to": "hand",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 1,
                         "look": True, "count": 1},
              "as": "t"},
             {"op": "may",
              "body": [{"op": "move",
                        "select": {"ref": "t",
                                   "filter": {"civs": ["fire"],
                                              "types": ["creature"]},
                                   "count": "all"},
                        "to": "bz", "reason": "put"}]}]},
    ],
    "keywords": ["double_breaker"],
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_family_resolved():
    import json
    rej_ids = {json.loads(l)["id"]
               for l in REJ.read_text(encoding="utf-8").splitlines()}
    for cid, form in ((IROHAS, FORM_IROHAS), (PURPLE, FORM_PURPLE)):
        assert cid not in rej_ids
        a = _registered(cid)
        assert {k: v for k, v in a.items() if k != "source"} == form


def test_parse_converted_forms():
    for form in (FORM_IROHAS, FORM_PURPLE):
        parse_card(form, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _drive(e, cast=None, choose_defn=None, stop=None, log=None):
    for _ in range(600):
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
        elif kind == "block":
            idx = next((i for i, k in enumerate(keys)
                        if "no_block" in k or k == "pass"), None)
            e.answer([idx] if idx is not None else [0])
        elif kind == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])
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


def test_real_irohas_source_restriction():
    """実カード: 火の呪文 T006 の対象に選べず、水の呪文
    T453 では破壊される。火のクリーチャーには攻撃されない。"""
    e = scenario.build(R, {
        "p0": {"bz": [IROHAS, "T001"]},
        "p1": {"hand": ["T006"], "mana": ["T277"] * 3,
               "bz": ["T277", "T009"]},
        "filler": "T001", "seed": 527})
    target = next(c for c in e.zlist("bz", 0)
                  if e.s.cards[c].defn == IROHAS)
    fire_atk = next(c for c in e.zlist("bz", 1)
                    if e.s.cards[c].defn == "T277")
    water_atk = next(c for c in e.zlist("bz", 1)
                     if e.s.cards[c].defn == "T009")
    assert e.permits(target, "be_attacked", fire_atk) is False
    assert e.permits(target, "be_attacked", water_atk) is True
    log = []
    _drive(e, cast=(1, "T006"), choose_defn="T001",
           stop=lambda e: _in_zone(e, "graveyard", 0, "T001"), log=log)
    picks = [ks for _, pl, k, ks in log
             if pl == 1 and any("T001" in key or IROHAS in key
                                for key in ks)]
    assert picks and all(not any(IROHAS in key for key in ks)
                         for ks in picks)
    assert _in_zone(e, "bz", 0, IROHAS)


def test_real_purple_bounce_trigger():
    """実カード: バウンスで誘発し、山札の上の火の T277 が
    出る。水の呪文の対象には選べない。"""
    e = scenario.build(R, {
        "p0": {"bz": [PURPLE, "T001"], "deck": ["T277", "T001", "T001"]},
        "p1": {"hand": ["T140"], "mana": ["T003", "T009", "T001"]},
        "filler": "T001", "seed": 531})
    z = e.s.zones["deck"][0]
    cid = next(c for c in z if e.s.cards[c].defn == "T277")
    z.remove(cid)
    z.insert(0, cid)
    log = []
    _drive(e, cast=(1, "T140"), choose_defn="T001",
           stop=lambda e: _in_zone(e, "bz", 0, "T277"), log=log)
    picks = [ks for _, pl, k, ks in log
             if pl == 1 and any("T001" in key or PURPLE in key
                                for key in ks)]
    assert picks and all(not any(PURPLE in key for key in ks)
                         for ks in picks)
    assert _in_zone(e, "hand", 0, "T001")
    assert _in_zone(e, "bz", 0, "T277")
