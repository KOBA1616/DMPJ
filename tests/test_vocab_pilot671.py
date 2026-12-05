# -*- coding: utf-8 -*-
"""第671弾: bads — B・A・D・S 2（コストを２少なくしてもよい。そうしたら、
自分の手札を１枚捨てる）＋ビートジョッキーを出してバトルさせる呪文。

形: 新語彙なし。既存部品のみ。
- B・A・D・S は static {zone: hand, affects: self,
  mod: {opt_reduce: {amount: 2, do: {select: {zone: hand, owner: you},
  min: 1, max: 1, move_to: graveyard}}}}（dm22sd1-003 のアビスラッシュ形。
  `then: discard` は存在しない——opt_reduce.then の列挙は destroy /
  deck_bottom_draw / entry_destroy / destroy_own / attack_destroy のみで、
  手札を捨てる支払い行動は do（燃料）で表す。dm23ex3-t08 は呪文自身の
  opt_reduce の先例）。
- 「ビートジョッキー・クリーチャーを１体、自分の手札から出してもよい」は
  op: may ＋ op: play_free（dm22rp1-028 の「手札から出してもよい」形。
  dmex14-055 も play_free）。出したカードは play_free の as: bj で束縛する。
- 「その２体をバトルさせる」は op: force_battle a: {ref: bj}
  b: {相手のクリーチャー}（dmrp14-021 / dmrp15-004 の may＋force_battle 形）。
- 「そのターンの終わりに、そのビートジョッキーを破壊する」は
  delayed_trigger {event: turn_end} ＋ op: destroy select: {ref: bj}
  （dm22ex1-031 のバトル勝利時誘発の「B・A・D を持つビートジョッキーを
  出してターンの終わりに破壊する」形と同一。may の body 内に play_free と
  delayed_trigger を並べる）。
- バトルと遅延破壊は may の body 内に置くため、出さなかった（may で no、
  または手札にビートジョッキーが無い）場合は何も起きない。

テスト上の注意:
- 唱える時の軽減選択は choose_cards ["reduce", "normal"]、捨てる札の選択も
  choose_cards（手札のカード key）。keys で区別すること。
- マナは火の実カードを異なる defn で揃える（第669弾の FIRE_MANA）。
  支払いが1通りなら pay_mana 決定は出ない。
- 停止は相手ターン2開始の charge 決定（e.s.turn == 2）で取ること。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1603 = {
    "id": "T1603", "name": "必駆蛮触礼亞型",
    "types": ["spell"], "civs": ["fire"],
    "cost": 5, "mana": 1,
    "text": ("B・A・D・S 2（この呪文を唱えるコストを２少なくしてもよい。そうしたら、自分の手札を１枚捨てる）\n"
             "ビートジョッキー・クリーチャーを１体、自分の手札から出してもよい。そうしたら、相手のクリーチャーを１体選ぶ。その２体をバトルさせる。そのターンの終わりに、そのビートジョッキーを破壊する。"),
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"opt_reduce": {"amount": 2,
                                "do": {"select": {"zone": "hand",
                                                  "owner": "you"},
                                       "min": 1, "max": 1,
                                       "move_to": "graveyard"}}}},
    ],
    "spell": [
        {"op": "may",
         "body": [
             {"op": "play_free",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "race_has": "ビートジョッキー"},
                         "count": 1},
              "as": "bj"},
             {"op": "force_battle",
              "a": {"ref": "bj"},
              "b": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]},
                    "count": 1}},
             {"op": "delayed_trigger",
              "when": {"event": "turn_end"},
              "effect": [{"op": "destroy", "select": {"ref": "bj"}}]},
         ]},
    ],
    "source": {"official": "pilot671", "review": "synthetic"},
}

SPELL = "T1603"
BEAT = "T1604"  # 踏み台のビートジョッキー（火・コスト3・パワー3000）
DUMMY = "T001"  # 非ビートジョッキーの踏み台（種族 テスト・捨て札役）
FIRE3 = ["dm01-097", "dm01-098", "dm11-050"]
FIRE5 = FIRE3 + ["dm16-050", "dm18-124"]


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    """mode == "reduce": 手札 [T1603, T001, T1604]、火マナ3枚。
    reduce を選び T001 を捨てて3マナで唱え、T1604 を出して相手の T001 と
    バトルさせ、ターン終わりに T1604 が破壊される。
    mode == "normal": 手札 [T1603, T1604]、火マナ5枚。軽減せず5マナで唱え、
    同じくバトル＋ターン終わりの破壊。
    mode == "no_bj": 手札 [T1603]、火マナ5枚。軽減せず唱え、may で no。
    何も起きない。いずれも相手ターン2開始の charge 決定で照合する。
    """
    if mode == "reduce":
        p0 = {"hand": [SPELL, DUMMY, BEAT], "mana": list(FIRE3),
              "bz": [], "deck": [DUMMY], "shield": [DUMMY] * 5}
    elif mode == "normal":
        p0 = {"hand": [SPELL, BEAT], "mana": list(FIRE5),
              "bz": [], "deck": [DUMMY], "shield": [DUMMY] * 5}
    else:  # no_bj
        p0 = {"hand": [SPELL], "mana": list(FIRE5),
              "bz": [], "deck": [DUMMY], "shield": [DUMMY] * 5}
    p1 = {"bz": [DUMMY], "mana": [DUMMY] * 5, "deck": [DUMMY],
          "shield": [DUMMY] * 5}
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    st = {"cast": False, "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1 and e.s.turn == 2:
            assert st["cast"], "T1603 を唱えていない"
            if mode == "reduce":
                assert sorted(_defns(e, "graveyard", 0)) == \
                    sorted([DUMMY, SPELL, BEAT]), _defns(e, "graveyard", 0)
                assert sorted(_defns(e, "graveyard", 1)) == [DUMMY], \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                mana = e.zlist("mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 3
            elif mode == "normal":
                assert sorted(_defns(e, "graveyard", 0)) == \
                    sorted([SPELL, BEAT]), _defns(e, "graveyard", 0)
                assert sorted(_defns(e, "graveyard", 1)) == [DUMMY], \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                mana = e.zlist("mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 5
            else:  # no_bj
                assert sorted(_defns(e, "graveyard", 0)) == [SPELL], \
                    _defns(e, "graveyard", 0)
                assert _defns(e, "graveyard", 1) == [], \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [DUMMY], _bz_defns(e, 1)
                mana = e.zlist("mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 5
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if not st["cast"] and f"play:{SPELL}" in keys:
                e.answer([keys.index(f"play:{SPELL}")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_cards":
            if keys == ["reduce", "normal"]:
                e.answer([0] if mode == "reduce" else [1])
            elif any("T001" in k for k in keys):
                e.answer([[i for i, k in enumerate(keys)
                           if "T001" in k][0]])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            # may: ビートジョッキーを出すか。no_bj では no。
            e.answer([0] if mode != "no_bj" else [1])
        elif kind == "attack":
            if "pass" in keys:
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


def test_pilot671_parse():
    assert parse_card(FORM_T1603, TABLES) is not None


def test_pilot671_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1603))
    assert errs == [], [e.message for e in errs]


def test_pilot671_invalid():
    # opt_reduce.then に discard は無い（do で表す）。未知の then は DefError。
    bad = copy.deepcopy(FORM_T1603)
    bad["abilities"][0]["mod"]["opt_reduce"] = {"amount": 2, "then": "discard"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot671_bads_reduce_and_discard(rules):
    """B・A・D・S: 手札1枚を捨てて2少なくし、3マナで唱えられる。"""
    st = _run(rules, "reduce")
    assert st["cast"] and st["checked"]


def test_pilot671_bads_normal_cost(rules):
    """軽減しない場合は5マナで唱え、同じくバトル＋ターン終わりの破壊。"""
    st = _run(rules, "normal")
    assert st["cast"] and st["checked"]


def test_pilot671_bads_no_beat_jockey(rules):
    """ビートジョッキーが無ければ may で no を選び、何も起きない。"""
    st = _run(rules, "no_bj")
    assert st["cast"] and st["checked"]
