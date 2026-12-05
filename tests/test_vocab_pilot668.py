# -*- coding: utf-8 -*-
"""第668弾: conditional_player_attack_permission —
「自分のコスト６以上のクリーチャーが出た時、このターン、そのクリーチャーは
相手プレイヤーを攻撃できる。このターン中に攻撃したら、ターンの終わりに
そのクリーチャーを山札の下に置く」（＋コスト６以上のカードを使うコスト−1）。

形: trigger（出た時）で choose {ref: event.subject} as: entered → modify
{allow: [attack_summoning_sick], deny: [attack_creature]} duration end_of_turn
（dm26ex2-007 の先例。attack_player は既定で許可されているので allow には
入れない）＋ delayed_trigger {turn_end} の effect 内で op: if {turn_count
{kind: attack_by, ref: entered} >= 1} then [move to deck bottom]。
delayed_trigger 自体に if は無い（ops.py の宣言に if が無い）ため、条件は
effect 内の op: if で書く。コスト軽減は static {affects: {owner: you,
zone: hand, filter: {cost_ge: 6}}, mod: {cost: -1, cost_min: 1}}。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1598 = {
    "id": "T1598", "name": "メトロ＝トロノーム型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 2, "power": 1000, "races": ["アビスロイヤル"], "mana": 1,
    "keywords": ["slayer"],
    "text": ("スレイヤー（このクリーチャーがバトルする時、バトルの後、相手クリーチャーを破壊する）\n"
             "自分のコスト６以上のカードを使うコストを１少なくする。ただし、コストは０以下にはならない。\n"
             "自分のコスト６以上のクリーチャーが出た時、このターン、そのクリーチャーは相手プレイヤーを攻撃できる。"
             "このターン中に攻撃したら、ターンの終わりにそのクリーチャーを山札の下に置く。"),
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"cost_ge": 6}},
         "mod": {"cost": -1, "cost_min": 1}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "cost_ge": 6}}},
         "effect": [
             {"op": "choose", "select": {"ref": "event.subject"},
              "as": "entered"},
             {"op": "modify", "select": {"ref": "entered"},
              "mod": {"allow": [{"action": "attack_summoning_sick"}],
                      "deny": ["attack_creature"]},
              "duration": "end_of_turn"},
             {"op": "delayed_trigger", "when": {"event": "turn_end"},
              "effect": [
                  {"op": "if",
                   "cond": {"cmp": [{"turn_count": {"kind": "attack_by",
                                                    "ref": "entered"}},
                                    ">=", 1]},
                   "then": [{"op": "move", "select": {"ref": "entered"},
                             "to": "deck", "reason": "put",
                             "position": "bottom"}]},
              ]},
         ]},
    ],
    "source": {"official": "pilot668", "review": "synthetic"},
}

GUARDIAN = "T1598"
# 踏み台: 闇・コスト6・能力なし・W・ブレイカー（dm01-s06）。コスト5・能力なしの
# 境界対照は dm03-027（闇・コスト5）。
BIG = "dm01-s06"
SMALL = "dm03-027"
MANA = ["dm01-023", "dm20-044", "dm22-044", "dm24rp3-039", "dm24ex3-059"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    """mode == "attack": BIG を5マナで召喚（軽減−1の証明）し、プレイヤーを攻撃
    （攻撃許可の証明）すると、ターンの終わりに山札の下へ行く。
    mode == "no_attack": BIG を召喚するが攻撃しないと、ターンの終わりにも
    バトルゾーンに残る。
    mode == "boundary": コスト5の SMALL を4マナでは出せない（軽減はコスト6以上だけ）。
    照合点は相手ターン2開始の charge 決定。
    """
    hand = [BIG] if mode in ("attack", "no_attack") else [SMALL]
    mana = MANA if mode in ("attack", "no_attack") else MANA[:4]
    e = setup(rules,
              {"hand": hand, "mana": mana,
               "bz": [GUARDIAN], "deck": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = {"summoned": False, "attacked": False, "saw_attack": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1:
            assert st["checked"] is False
            if mode == "attack":
                assert st["summoned"], "BIG を召喚していない"
                assert st["attacked"], "BIG でプレイヤー攻撃をしていない"
                assert BIG in _defns(e, "deck", 0), \
                    f"BIG が山札の下に無い: deck={_defns(e, 'deck', 0)[:5]} bz={_defns(e, 'bz', 0)}"
                assert BIG not in _defns(e, "bz", 0), _defns(e, "bz", 0)
                assert len(_defns(e, "shield", 1)) == 3, \
                    _defns(e, "shield", 1)
            elif mode == "no_attack":
                assert st["summoned"], "BIG を召喚していない"
                assert not st["attacked"], "攻撃していないはず"
                assert BIG in _defns(e, "bz", 0), _defns(e, "bz", 0)
                assert len(_defns(e, "shield", 1)) == 5, \
                    _defns(e, "shield", 1)
            else:
                assert not st["summoned"], "SMALL が出てしまった"
                assert SMALL in _defns(e, "hand", 0), _defns(e, "hand", 0)
            assert GUARDIAN in _defns(e, "bz", 0), _defns(e, "bz", 0)
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode in ("attack", "no_attack") and not st["summoned"] \
                    and f"play:{BIG}" in keys:
                e.answer([keys.index(f"play:{BIG}")])
                st["summoned"] = True
            elif mode == "boundary":
                assert f"play:{SMALL}" not in keys, keys
                if "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d["min"])))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            # 攻撃決定は攻撃するたびに再提示される（残りの攻撃者で攻撃するか pass するか）。
            # 1回目で BIG がプレイヤーを攻撃し、2回目以降は pass する。
            if mode == "attack" and not st["attacked"]:
                assert f"attack:{BIG}:player" in keys, keys
                assert f"attack:{BIG}:T001" not in keys, keys
                e.answer([keys.index(f"attack:{BIG}:player")])
                st["attacked"] = True
                st["saw_attack"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
            if mode != "attack" and not st["saw_attack"]:
                st["saw_attack"] = True
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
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


def test_pilot668_parse():
    assert parse_card(FORM_T1598, TABLES) is not None


def test_pilot668_form_matches_json_schema():
    import json

    import jsonschema
    from pathlib import Path
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1598))
    assert errs == [], [e.message for e in errs]


def test_pilot668_invalid():
    # when の subject フィルタは pattern の未知値を検証しない（cost_ge の値も
    # 無条件に受理される）ため、invalid の題材には deny の未知アクションを使う。
    bad = dict(FORM_T1598)
    bad["abilities"] = [
        {"kind": "static", "affects": "self",
         "mod": {"deny": ["nonsense_action"]}},
    ]
    with pytest.raises(Exception):
        parse_card(bad, TABLES)


def test_pilot668_attack_then_deck_bottom(rules):
    """コスト6を5マナで召喚し、プレイヤーを攻撃するとターンの終わりに山札の下へ。"""
    st = _run(rules, "attack")
    assert st["summoned"] and st["attacked"] and st["checked"]


def test_pilot668_no_attack_stays(rules):
    """攻撃しなければターンの終わりにもバトルゾーンに残る。"""
    st = _run(rules, "no_attack")
    assert st["summoned"] and not st["attacked"] and st["checked"]


def test_pilot668_cost5_gets_no_reduction(rules):
    """コスト5のカードには軽減が付かず、4マナでは出せない。"""
    st = _run(rules, "boundary")
    assert not st["summoned"] and st["checked"]
