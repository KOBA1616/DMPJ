"""第729弾パイロット: cost_matching_selection（捨てたカードと同じコストのクリーチャーを破壊）。

実カード dm25ex2-cho037 ハンプティ・ルピア（光/闇/火コスト3、G・ストライク）の形:
「このクリーチャーが出た時、相手の手札を見て1枚選び、捨てさせる。その後、その
捨てたカードと同じコストの相手のクリーチャーを1体選び、破壊する。」

新語彙なし。既存の組合せで書ける:
- 手札を見て選んで捨てさせる = choose {zone: hand, owner: opp, look: true,
  count: 1, as: d} ＋ move {ref: d, to: graveyard, reason: discard}
  （dm24-053 ミミズークと同じイディオム）。
- 「同じコスト」= filter の cost_ge / cost_le は式を値に取れるため、
  {cost_ge: {cost_of: d}, cost_le: {cost_of: d}} で一致を表す
  （cost_of の前例は converted 内に既存）。

T1713 ハンプティ型で検証する:
(1) コスト3の手札を捨てさせると、コスト3の相手クリーチャーが破壊され、
    コスト2のクリーチャーは残る。
(2) コスト2の手札を捨てさせると、破壊対象もコスト2に追随する（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_DM25EX2_CHO037 = {
    "id": "dm25ex2-cho037",
    "name": "ハンプティ・ルピア",
    "types": ["creature"],
    "civs": ["light", "darkness", "fire"],
    "cost": 3,
    "power": 3500,
    "races": ["アーマード・ファイアー・バード"],
    "mana": 1,
    "keywords": ["g_strike"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp", "look": True, "count": 1},
              "as": "d"},
             {"op": "move",
              "select": {"ref": "d", "count": "all"},
              "to": "graveyard", "reason": "discard"},
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "cost_ge": {"cost_of": "d"},
                                    "cost_le": {"cost_of": "d"}},
                         "count": 1}},
         ]},
    ],
    "text": "G・ストライク。このクリーチャーがバトルゾーンに出た時、相手の手札を見て１枚選び、捨てさせる。その後、その捨てたカードと同じコストの相手のクリーチャーを１体選び、破壊する。",
    "source": {"official": "dm25ex2-cho037", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot729_parse():
    parse_card(copy.deepcopy(FORM_DM25EX2_CHO037), TABLES)
    parse_card(find(PROTO, "T1713"), TABLES)


def test_pilot729_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM25EX2_CHO037)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot729_invalid_forms():
    bad = copy.deepcopy(FORM_DM25EX2_CHO037)
    bad["abilities"][0]["effect"][2]["select"]["filter"]["cost_le"] = {"bogus_expr": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM25EX2_CHO037)
    bad["abilities"][0]["when"] = {"event": "bogus", "subject": "self"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _zone_defns(e, p, zone):
    return sorted(c.defn for c in e.s.cards
                  if c.controller == p and c.zone == zone)


def _play_and_resolve(e, discard_defn):
    played = False
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T1713" in keys and not played:
            e.answer([keys.index("play:T1713")])
            played = True
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("defn") == discard_defn]
            e.answer(idx[:1] if idx else list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if played and _zone_defns(e, 1, "graveyard"):
            for _ in range(20):
                d = e.advance()
                if d is None:
                    break
                k2 = [o["key"] for o in d["options"]]
                if "pass" in k2:
                    e.answer([k2.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            break
    return played


def _setup(rules, opp_hand):
    return scenario.build(rules, {
        "p0": {"hand": ["T1713"], "mana": ["T1713"] * 3,
               "shield": ["T001"], "deck": ["T001"] * 10},
        "p1": {"hand": opp_hand, "bz": ["T004", "T001"],
               "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot729_cost3_discard_destroys_cost3(rules):
    e = _setup(rules, ["T004"])  # T004 はコスト3
    assert _play_and_resolve(e, "T004")
    gy = _zone_defns(e, 1, "graveyard")
    assert gy.count("T004") == 2       # 捨てた手札＋破壊された場の1体
    assert "T001" in _zone_defns(e, 1, "bz")  # コスト2は残る


def test_pilot729_cost2_discard_destroys_cost2(rules):
    e = _setup(rules, ["T001"])  # T001 はコスト2
    assert _play_and_resolve(e, "T001")
    gy = _zone_defns(e, 1, "graveyard")
    assert "T001" in gy                # 捨てた手札
    assert "T004" in _zone_defns(e, 1, "bz")  # コスト3は残る
    assert _zone_defns(e, 1, "bz").count("T001") == 0  # コスト2の場が破壊された
