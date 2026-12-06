"""第749弾パイロット: opponent_choice_branch（相手に手札を「見ないで」選ばせる）。

実カード dmrp08-g02 水晶邪龍 デスティニア:
「マナ武装 4：このクリーチャーがバトルゾーンに出た時、自分のマナゾーンに
多色カードが4枚以上あれば、自分の手札を山札に加えてシャッフルし、
カードを4枚引き、その後、相手に自分の手札を1枚見ないで選ばせてから、
それを見せる。それがクリーチャーなら、バトルゾーンに出してもよい」

形: 新語彙なし。部品はすべて既存:
- マナ武装は if {cmp: [{count: {zone: mana, owner: you, filter:
  {multicolor: true}}}, >=, 4]} の分岐（dm24bd4-011 の先例）。
- 手札を山札に加えるは move {zone: hand, count: all, to: deck,
  reason: put}、シャッフルは shuffle、4枚引くは draw {count: 4}。
- 「見ないで選ばせる」は chooser: opp の choose。手札は相手から
  見えないため、選択肢は伏せて提示される（selector の hidden 処理）。
- 「それがクリーチャーなら」は if {exists: {ref: picked, filter:
  {types: [creature]}}}、出すのは may の move reason: put。
- W・ブレイカーと「ブロックされない」は partial の keywords
  [double_breaker, unblockable] のまま。

T1733 デスティニア型で検証する:
(1) マナ武装成立＋引いた中にクリーチャー: 相手が選んだクリーチャーが
    手札から出て、手札は3枚になる。
(2) マナ武装成立＋引いたのがすべて呪文: 選ばれても出ず、手札は4枚。
(3) マナ武装不成立（多色3枚）: 何も起きない（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_ABILITY = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "if",
         "cond": {"cmp": [
             {"count": {"zone": "mana", "owner": "you",
                        "filter": {"multicolor": True}}},
             ">=", 4]},
         "then": [
             {"op": "move",
              "select": {"zone": "hand", "owner": "you", "count": "all"},
              "to": "deck", "reason": "put"},
             {"op": "shuffle", "player": "you"},
             {"op": "draw", "player": "you", "count": 4},
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "chooser": "opp", "count": 1},
              "as": "picked"},
             {"op": "if",
              "cond": {"exists": {"ref": "picked",
                                  "filter": {"types": ["creature"]}}},
              "then": [
                  {"op": "may", "body": [
                      {"op": "move",
                       "select": {"ref": "picked", "count": "all"},
                       "to": "bz", "reason": "put"}]}]},
         ]},
    ],
}

FORM_DMRP08_G02 = {
    "id": "dmrp08-g02",
    "name": "水晶邪龍 デスティニア",
    "types": ["creature"],
    "civs": ["water", "darkness"],
    "cost": 7,
    "power": 7000,
    "races": ["クリスタル・コマンド・ドラゴン", "デーモン・コマンド・ドラゴン"],
    "mana": 1,
    "keywords": ["double_breaker", "unblockable"],
    "text": "W・ブレイカー\nこのクリーチャーはブロックされない。\nマナ武装 ４：このクリーチャーがバトルゾーンに出た時、自分のマナゾーンに多色カードが４枚以上あれば、自分の手札を山札に加えてシャッフルし、カードを４枚引き、その後、相手に自分の手札を１枚見ないで選ばせてから、それを見せる。それがクリーチャーなら、バトルゾーンに出してもよい。",
    "abilities": [_ABILITY],
    "source": {"official": "dmrp08-g02", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot749_parse():
    parse_card(copy.deepcopy(FORM_DMRP08_G02), TABLES)
    parse_card(find(PROTO, "T1733"), TABLES)


def test_pilot749_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMRP08_G02)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot749_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP08_G02)
    bad["abilities"][0]["effect"][0]["then"][3]["select"]["chooser"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMRP08_G02)
    bad["abilities"][0]["effect"][0]["then"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, pick_defn=None):
    s = e.s
    played = False
    for _ in range(400):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 0 and not played \
                and "play:T1733" in keys:
            played = True
            e.answer([keys.index("play:T1733")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            idxs = []
            if pick_defn:
                for i, o in enumerate(opts):
                    if "cid" in o and e.s.cards[o["cid"]].defn == pick_defn \
                            and len(idxs) < d["max"]:
                        idxs.append(i)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if played and s.active == 1:
            return


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def test_pilot749_busou_creature_put(rules):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1733", "T003"], "mana": ["T415"] * 7,
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    _drive(e, pick_defn="T001")
    assert "T001" in _bz(e, 0)               # 選ばれたクリーチャーが出た
    assert len(_defns(e, "hand")) == 3       # 4枚引いて1枚出た


def test_pilot749_busou_all_spells_no_put(rules):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1733", "T003"], "mana": ["T415"] * 7,
               "deck": ["T003"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    _drive(e, pick_defn="T003")
    assert _bz(e, 0) == ["T1733"]            # 呪文は出ない
    assert len(_defns(e, "hand")) == 4       # 4枚引いたまま


def test_pilot749_no_busou_no_effect(rules):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1733", "T003"],
               "mana": ["T415"] * 3 + ["T003"] * 2 + ["T008"] * 2,
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    _drive(e)
    assert _bz(e, 0) == ["T1733"]
    assert _defns(e, "hand") == ["T003"]     # 手札は動かない
