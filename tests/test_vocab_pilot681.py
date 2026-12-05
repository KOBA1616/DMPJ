# -*- coding: utf-8 -*-
"""第681弾: random_selection — 出た時、カードを2枚引く。その後、自分の
手札を相手に2枚見ないで選ばせ、好きな順序で山札の一番下に置く。

形: 新語彙なし。確立形の組み合わせのみ。
- CIP 誘発は when {event: move, to: bz, subject: self}（第551弾）。
- 「見ないで選ばせ」は chooser: random（第185弾の確立形。決定を出さず
  無作為に n 枚選ぶ。選ぶ側に情報が無い盲目選択は乱択が忠実な模型）。
- 山札の一番下へ好きな順序で置くのは move {to: deck, position: bottom,
  reason: put, order: choose}（dmrp04m-006 の確立形。order_cards の決定
  が出る）。

テスト上の注意:
- 召喚は main で行う（setup 配置では CIP は発火しない）。マナは水の
  T030×3（光/水の双色。コスト3の水を払える）。
- 効果の前後で手札・山札の枚数は変わらない（引く2枚と底へ行く2枚で相殺）。
  そのため停止条件には e.s.turn >= 2 を入れて、召喚直後（ターン1）に
  止まらないようにする。停止は相手ターン2の charge 決定で、自分の
  ターン3開始ドローが混ざる前に止まる。
- 選ばれた2枚は乱択のため事前には分からない。フィラーに T003（呪文）
  を使い、初期手札の3枚（T004/T005/T002）と引いた2枚（T003×2）の
  多重集合から、効果後の手札を引いた残りを「選ばれた2枚」として求め、
  山札の末尾2枚と多重集合で照合する。
- 山札のリストは先頭が上・末尾が下（position: bottom は末尾へ追加）。
"""
import copy
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1623 = {
    "id": "T1623", "name": "奇天烈 サイコロン型",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 4000, "mana": 1,
    "races": ["マジック・コマンド", "侵略者"],
    "text": ("このクリーチャーがバトルゾーンに出た時、カードを２枚引く。"
             "その後、自分の手札を相手に２枚見ないで選ばせ、"
             "好きな順序で山札の一番下に置く。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "draw", "count": 2},
                    {"op": "choose",
                     "select": {"zone": "hand", "owner": "you",
                                "chooser": "random", "count": 2},
                     "as": "c"},
                    {"op": "move",
                     "select": {"ref": "c", "count": "all"},
                     "to": "deck", "position": "bottom",
                     "reason": "put", "order": "choose"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _drive(e, stop, summons=None, limit=800):
    """汎用ドライバ（第197弾の召喚対応＋第263弾の形）。"""
    summons = list(summons or [])
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and summons:
            want = f"play:{summons[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                summons.pop(0)
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def test_pilot681_parse():
    t = parse_card(FORM_T1623, TABLES)
    assert [a["kind"] for a in t.abilities] == ["trigger"]
    eff = t.abilities[0]["effect"]
    assert eff[0] == {"op": "draw", "count": 2}
    assert eff[1]["select"]["chooser"] == "random"
    assert eff[1]["select"]["count"] == 2
    assert eff[2]["to"] == "deck" and eff[2]["position"] == "bottom"
    assert eff[2]["order"] == "choose"
    assert t.abilities[0]["when"] == {"event": "move", "to": "bz",
                                       "subject": "self"}


def test_pilot681_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1623))
    assert errs == [], [e.message for e in errs]


def test_pilot681_invalid():
    # move の position は既知の値だけ。
    bad = copy.deepcopy(FORM_T1623)
    bad["abilities"][0]["effect"][2]["position"] = "middle"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot681_draw_then_bottom_two(rules):
    """引く2枚と底へ行く2枚。選ばれた2枚が山札の一番下に並ぶ。"""
    e = setup(rules, {"hand": ["T1623", "T004", "T005", "T002"],
                      "mana": ["T030"] * 3},
              {}, filler="T003")
    _drive(e, lambda e: e.s.turn >= 2 and len(e.zlist("hand", 0)) == 3
           and len(e.zlist("deck", 0)) == 15,
           summons=["T1623"])
    assert any(e.s.cards[c].defn == "T1623" for c in e.zlist("bz", 0))
    assert len(e.zlist("hand", 0)) == 3
    assert len(e.zlist("deck", 0)) == 15
    # 効果前の手札（初期3枚＋引いた T003×2）から効果後の手札を引いた残りが
    # 選ばれた2枚。山札の末尾2枚と多重集合で一致する。
    before = Counter(["T004", "T005", "T002", "T003", "T003"])
    after = Counter(_defns(e, "hand", 0))
    chosen = before - after
    assert sum(chosen.values()) == 2
    bottom = Counter(_defns(e, "deck", 0)[-2:])
    assert bottom == chosen


def test_pilot681_whole_hand_to_bottom(rules):
    """手札が引いた2枚だけなら、両方とも底へ行き手札は0枚になる。"""
    e = setup(rules, {"hand": ["T1623"], "mana": ["T030"] * 3},
              {}, filler="T003")
    _drive(e, lambda e: e.s.turn >= 2 and len(e.zlist("hand", 0)) == 0
           and len(e.zlist("deck", 0)) == 15,
           summons=["T1623"])
    assert any(e.s.cards[c].defn == "T1623" for c in e.zlist("bz", 0))
    assert len(e.zlist("hand", 0)) == 0
    assert len(e.zlist("deck", 0)) == 15
    assert Counter(_defns(e, "deck", 0)[-2:]) == Counter(["T003", "T003"])
