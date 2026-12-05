# -*- coding: utf-8 -*-
"""第675弾: shield_swap — 「自分のシールドカードを１枚見る。そのカードと、
自分の山札の上から１枚目を入れ替えてもよい」（夜に吹くシト）。

形: 新語彙なし。確立形の組み合わせのみ。CIP 誘発（when move to bz subject self）
＋ may [choose（シールド1枚、look: true で「見る」）＋ choose（山札の上1枚、
from_top: 1 で自動束縛）＋ move シールド→山札の上（position: top）＋ move
山札の上→シールド（reason: charge）]。シールド選択は choose の look: true
（selectors が _card_option に look を渡す）で、決定の選択肢にカード名が出る。
山札の上は from_top かつ count 無しのため決定は出ず自動で束縛される。

テスト上の注意:
- シールドは指定5枚（T002/T004/T005/T007/T008）で、T002 を選ぶ。山札の上は
  filler の T001（setup の既定）。
- 選択肢の key は look: true のため "shield:T002:0" 形（_card_option）。
- may は kind "yes_no" で来る（op_may は ask kind "yes_no"）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1609 = {
    "id": "T1609", "name": "夜に吹くシト型",
    "types": ["creature"], "civs": ["light"],
    "cost": 2, "power": 1000, "mana": 1,
    "races": ["イニシエート", "月光王国"],
    "text": ("このクリーチャーがバトルゾーンに出た時、自分のシールドカードを１枚見る。"
             "そのカードと、自分の山札の上から１枚目を入れ替えてもよい。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "choose",
              "select": {"zone": "shield", "owner": "you", "count": 1,
                         "look": True},
              "as": "s"},
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 1,
                         "look": True},
              "as": "d"},
             {"op": "move", "select": {"ref": "s"}, "to": "deck",
              "reason": "put", "position": "top"},
             {"op": "move", "select": {"ref": "d"}, "to": "shield",
              "reason": "charge"},
         ]}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _answer_default(e, d, may_yes=True, pick_shield="T002"):
    keys = [o["key"] for o in d["options"]]
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] in ("yes_no", "may"):
        if not may_yes and keys == ["yes", "no"]:
            e.answer([keys.index("no")])
        else:
            e.answer([keys.index("yes") if "yes" in keys else 0])
    elif d["kind"] == "choose_cards" and any(k.startswith("shield:") for k in keys):
        # シールドの選択。look: true なので key に defn が出る。
        assert pick_shield is not None
        idx = next(i for i, k in enumerate(keys) if pick_shield in k)
        e.answer([idx])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d["min"])))


def drive(e, stop_at_play=None, max_steps=400, may_yes=True, pick_shield="T002"):
    """判断を既定の答えで処理し続ける。stop_at_play がメインの選択肢に出たらそれを出して止める。"""
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return "done"
        keys = [o["key"] for o in d["options"]]
        if stop_at_play and d["kind"] == "main" and stop_at_play in keys:
            e.answer([keys.index(stop_at_play)])
            return "played"
        _answer_default(e, d, may_yes, pick_shield)
    raise AssertionError("drive did not settle")


def drive_until(e, pred, max_steps=100, may_yes=True, pick_shield="T002"):
    """pred(d) が真になる決定まで既定回答で進める。その決定を返して止まる（答えない）。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        if pred(d):
            return d
        _answer_default(e, d, may_yes, pick_shield)
    raise AssertionError("condition never met")


def _spec():
    return {"hand": ["T1609"], "mana": ["T004", "T004"],
            "shield": ["T002", "T004", "T005", "T007", "T008"]}


def test_pilot675_parse():
    assert parse_card(FORM_T1609, TABLES) is not None


def test_pilot675_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1609))
    assert errs == [], [e.message for e in errs]


def test_pilot675_invalid():
    # choose の select の未知キーは DefError。
    bad = copy.deepcopy(FORM_T1609)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["bogus_xyz"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot675_shield_choice_is_revealed(rules):
    """シールドの選択肢は look: true でカード名が見える（「見る」）。"""
    e = setup(rules, _spec(), {})
    assert drive(e, "play:T1609") == "played"
    # may の yes_no まで進み、yes で答えてシールド選択の決定を取る。
    d = drive_until(e, lambda d: d["kind"] == "choose_cards")
    keys = [o["key"] for o in d["options"]]
    assert "shield:T002:0" in keys
    assert len(keys) == 5


def test_pilot675_swap(rules):
    """シールド1枚と山札の上1枚が入れ替わる。"""
    e = setup(rules, _spec(), {})
    shields = list(e.zlist("shield", 0))
    deck_top = e.zlist("deck", 0)[0]
    picked = next(c for c in shields if e.s.cards[c].defn == "T002")
    assert drive(e, "play:T1609") == "played"
    drive_until(e, lambda d: d["player"] == 1)
    # 選んだシールドが山札の一番上に、山札の上だったカードがシールドへ。
    assert e.zlist("deck", 0)[0] == picked
    assert e.s.cards[picked].zone == "deck"
    assert e.s.cards[deck_top].zone == "shield"
    assert deck_top in e.zlist("shield", 0)
    assert len(e.zlist("shield", 0)) == 5
    assert len(e.zlist("bz", 0)) == 1  # T1609 は場に残る


def test_pilot675_may_decline(rules):
    """may を辞退すれば何も変わらない。"""
    e = setup(rules, _spec(), {})
    shields = list(e.zlist("shield", 0))
    deck_top = e.zlist("deck", 0)[0]
    assert drive(e, "play:T1609", may_yes=False) == "played"
    drive_until(e, lambda d: d["player"] == 1, may_yes=False)
    assert list(e.zlist("shield", 0)) == shields
    assert e.zlist("deck", 0)[0] == deck_top
