# -*- coding: utf-8 -*-
"""第670弾: does_not_untap — 「メカではないクリーチャーはアンタップしない」。

形: 新語彙なし。既存部品のみ。
- シンパシー：メカは static {zone: hand, affects: self,
  mod: {cost: {amount: -1, count: {zone: bz, owner: you,
  filter: {types: [creature], race_has: メカ}}}, cost_min: 0}}
  （dm21-020 の登録先例と同形）。
- 出た時の全破壊は trigger {move to: bz, subject: self} ＋
  op: destroy {select: {zone: bz, owner: any,
  filter: {types: [creature], not_race_has: メカ}, count: all}}
  （dm23bd1-005 の全破壊形）。
- 「アンタップしない」は static {affects: {zone: bz, owner: any,
  filter: {types: [creature], not_race_has: メカ}},
  mod: {deny: [untap_at_start]}}（ターン開始のアンタップ判定は
  permits(c, "untap_at_start") を見る。dm22rp1-011 の自己形、
  dm10-033 のマナ域形が登録済み）。

第316・318弾で does_not_untap 家族（2件）は「自他2形が混在し他節も
重い」として却下されたが、自己形の dm22rp1-011 はラウンド455で
登録済みで、残るのは他形の dm25ex2-031 1件のみ。残る条項はすべて
確立済みの部品で表せるため、単独カードとして再評価して本弾で解消する。

テスト上の注意:
- bz は共有ゾーンのため、bz の照合は e.zlist("bz", p) ではなく
  e.bz_tops(p) で取ること。
- 多色クリーチャーの召喚には各文明のマナが要る。T1600（光/闇）の
  マナは光の T1601 と闇の T1602 を混ぜること（自然だけでは出せない）。
- 手札が空のターンの charge 決定は提示されないため、停止条件は
  charge の回数ではなく e.s.turn で取ること。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1600 = {
    "id": "T1600", "name": "神化計画完遂型",
    "types": ["creature"], "civs": ["light", "darkness"],
    "cost": 10, "power": 23000,
    "races": ["メカ・ゴッド", "アンノウン"], "mana": 1,
    "keywords": ["quad_breaker"],
    "text": ("シンパシー：メカ（自分のメカ１つにつき、このクリーチャーの召喚コストを１少なくする。ただしコストは０以下にはならない）\n"
             "Q・ブレイカー\n"
             "このクリーチャーが出た時、メカではないクリーチャーをすべて破壊する。\n"
             "メカではないクリーチャーはアンタップしない。"),
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"],
                                               "race_has": "メカ"}}},
                 "cost_min": 0}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "destroy",
                     "select": {"zone": "bz", "owner": "any",
                                "filter": {"types": ["creature"],
                                           "not_race_has": "メカ"},
                                "count": "all"}}]},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"],
                                "not_race_has": "メカ"}},
         "mod": {"deny": ["untap_at_start"]}},
    ],
    "source": {"official": "pilot670", "review": "synthetic"},
}

GUARDIAN = "T1600"
MECHA = "T1601"  # 踏み台のメカ・クリーチャー（光。proto.yaml に追加済み）
DARK = "T1602"  # 踏み台の闇クリーチャー（proto.yaml に追加済み）
DUMMY = "T001"  # 非メカの踏み台（種族 テスト）


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _bz_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    """mode == "untap": T1600 を場に置き、ターン1に自分の T001 と T1601 で
    プレイヤー攻撃してタップさせ、ターン2に相手の T001 でプレイヤー攻撃
    してタップさせる。自分のターン3開始の charge 決定（e.s.turn == 3）で、
    非メカの T001 はタップのまま・メカの T1601 はアンタップしていることを
    照合し、相手のターン4開始の charge 決定（e.s.turn == 4）で、相手の
    T001 もタップのままであることを照合する。
    mode == "cip": 手札の T1600 を10マナ（光5＋闇5）で召喚。CIP で両プレ
    イヤーの非メカがすべて破壊され、メカだけが残ることを相手ターン2開始の
    charge 決定で照合する。
    mode == "sympathy": メカ1体がいる状態で9マナ（光5＋闇4）だけ用意し、
    T1600 の召喚ができる（シンパシーで9コスト）ことを確かめる。
    """
    if mode == "untap":
        p0 = {"hand": [], "mana": [DUMMY] * 5,
              "bz": [GUARDIAN, DUMMY, MECHA], "deck": [DUMMY],
              "shield": [DUMMY] * 5}
        p1 = {"bz": [DUMMY], "mana": [], "deck": [DUMMY],
              "shield": [DUMMY] * 5}
    elif mode == "cip":
        p0 = {"hand": [GUARDIAN], "mana": [MECHA] * 5 + [DARK] * 5,
              "bz": [DUMMY, MECHA], "deck": [DUMMY], "shield": [DUMMY] * 5}
        p1 = {"bz": [DUMMY], "mana": [DUMMY] * 5, "deck": [DUMMY],
              "shield": [DUMMY] * 5}
    else:  # sympathy
        p0 = {"hand": [GUARDIAN], "mana": [MECHA] * 5 + [DARK] * 4,
              "bz": [MECHA], "deck": [DUMMY], "shield": [DUMMY] * 5}
        p1 = {"bz": [], "mana": [DUMMY] * 5, "deck": [DUMMY],
              "shield": [DUMMY] * 5}
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    st = {"summoned": False, "own_attacked": set(), "opp_attacked": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if mode == "untap" and d.get("player") == 0 \
                    and e.s.turn == 3:
                # 自分のターン3開始: 非メカはタップのまま、メカは起きている。
                assert e.s.cards[_bz_cid(e, 0, DUMMY)].tapped, \
                    "非メカの T001 がアンタップしてしまった"
                assert not e.s.cards[_bz_cid(e, 0, MECHA)].tapped, \
                    "メカの T1601 がアンタップしていない"
                assert not e.s.cards[_bz_cid(e, 0, GUARDIAN)].tapped, \
                    "T1600 自身がタップしている"
            elif mode == "untap" and d.get("player") == 1 \
                    and e.s.turn == 4:
                assert e.s.cards[_bz_cid(e, 1, DUMMY)].tapped, \
                    "相手の非メカ T001 がアンタップしてしまった"
                st["checked"] = True
                return st
            elif mode in ("cip", "sympathy") and d.get("player") == 1 \
                    and e.s.turn == 2:
                assert st["summoned"], "T1600 を召喚していない"
                if mode == "cip":
                    assert sorted(_bz_defns(e, 0)) == \
                        sorted([GUARDIAN, MECHA]), _bz_defns(e, 0)
                    assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                    assert DUMMY in _defns(e, "graveyard", 0), \
                        _defns(e, "graveyard", 0)
                    assert DUMMY in _defns(e, "graveyard", 1), \
                        _defns(e, "graveyard", 1)
                else:
                    mana = e.zlist("mana", 0)
                    assert len(mana) == 9, _defns(e, "mana", 0)
                    assert sum(1 for c in mana
                               if e.s.cards[c].tapped) == 9, \
                        [e.s.cards[c].defn for c in mana
                         if e.s.cards[c].tapped]
                st["checked"] = True
                return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode != "untap" and not st["summoned"] \
                    and f"play:{GUARDIAN}" in keys:
                e.answer([keys.index(f"play:{GUARDIAN}")])
                st["summoned"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if mode == "untap":
                pending = [x for x in (DUMMY, MECHA)
                           if x not in st["own_attacked"]
                           and f"attack:{x}:player" in keys]
                if pending:
                    e.answer([keys.index(f"attack:{pending[0]}:player")])
                    st["own_attacked"].add(pending[0])
                    continue
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if mode == "untap" and not st["opp_attacked"] \
                    and f"attack:{DUMMY}:player" in keys:
                e.answer([keys.index(f"attack:{DUMMY}:player")])
                st["opp_attacked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot670_parse():
    assert parse_card(FORM_T1600, TABLES) is not None


def test_pilot670_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1600))
    assert errs == [], [e.message for e in errs]


def test_pilot670_invalid():
    bad = copy.deepcopy(FORM_T1600)
    bad["abilities"][2]["mod"]["deny"] = ["not_an_action"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot670_non_mecha_do_not_untap(rules):
    """メカでないクリーチャーは両プレイヤーともアンタップしない。メカは起きる。"""
    st = _run(rules, "untap")
    assert st["checked"]


def test_pilot670_cip_destroys_non_mecha(rules):
    """出た時、メカでないクリーチャーをすべて破壊する。メカは残る。"""
    st = _run(rules, "cip")
    assert st["summoned"] and st["checked"]


def test_pilot670_sympathy_reduces_cost(rules):
    """シンパシー：メカ1体で召喚コストが9になり、9マナで召喚できる。"""
    st = _run(rules, "sympathy")
    assert st["summoned"] and st["checked"]
