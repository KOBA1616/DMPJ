"""第750弾パイロット: opponent_reveal_choice（相手が自分の手札から見せる2枚を選ぶ）。

実カード dmr01-090 呪いのシカバネ・キタロウ:
「このクリーチャーをバトルゾーンに出した時、相手は自身の手札から2枚
カードを選び、すべてのプレイヤーに見せる。そのうちの1枚を選び、
相手に捨てさせる」

rejects では「相手が自身の手札から選んで見せる」形が無いとされていたが、
新語彙なしで書ける:
- 相手が自分の手札から2枚選ぶのは choose {zone: hand, owner: opp,
  chooser: opp, count: 2}（選ぶ人と持ち主がともに相手）。
- 「見せる」は情報の開示で、束ねること自体が対象の固定になる:
  as: shown に束ねる。
- そのうち1枚を自分が選ぶのは choose {ref: shown, count: 1}
  （第452弾の参照束の部分選択）、捨てさせるのは move
  {ref: drop, to: graveyard, reason: discard}。

T1734 キタロウ型で検証する:
(1) 相手が T001 と T002 を見せ、自分が T002 を選ぶ → T002 が相手の
    墓地へ、相手の手札は T004 だけになる。
(2) 自分が T001 を選ぶ → T001 が墓地へ、相手の手札は T002 と T004。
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
        {"op": "choose",
         "select": {"zone": "hand", "owner": "opp", "chooser": "opp",
                    "count": 2},
         "as": "shown"},
        {"op": "choose",
         "select": {"ref": "shown", "count": 1},
         "as": "drop"},
        {"op": "move",
         "select": {"ref": "drop", "count": "all"},
         "to": "graveyard", "reason": "discard"},
    ],
}

FORM_DMR01_090 = {
    "id": "dmr01-090",
    "name": "呪いのシカバネ・キタロウ",
    "types": ["creature"],
    "civs": ["darkness"],
    "cost": 4,
    "power": 2000,
    "races": ["ゴースト", "ハンター"],
    "mana": 1,
    "text": "このクリーチャーをバトルゾーンに出した時、相手は自身の手札から２枚カードを選び、すべてのプレイヤーに見せる。そのうちの１枚を選び、相手に捨てさせる。",
    "abilities": [_ABILITY],
    "source": {"official": "dmr01-090", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot750_parse():
    parse_card(copy.deepcopy(FORM_DMR01_090), TABLES)
    parse_card(find(PROTO, "T1734"), TABLES)


def test_pilot750_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMR01_090)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot750_invalid_forms():
    bad = copy.deepcopy(FORM_DMR01_090)
    bad["abilities"][0]["effect"][0]["select"]["chooser"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMR01_090)
    bad["abilities"][0]["effect"][2]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, pick_queue):
    s = e.s
    played = False
    queue = list(pick_queue)
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 0 and not played \
                and "play:T1734" in keys:
            played = True
            e.answer([keys.index("play:T1734")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            wants = queue.pop(0) if queue else []
            idxs = []
            for want in wants:
                for i, o in enumerate(opts):
                    if "cid" in o and e.s.cards[o["cid"]].defn == want \
                            and i not in idxs:
                        idxs.append(i)
                        break
                if len(idxs) >= d["max"]:
                    break
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if played and s.active == 1:
            return


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _setup(rules):
    return scenario.build(rules, {
        "p0": {"hand": ["T1734"], "mana": ["T008"] * 4,
               "deck": ["T001"] * 8, "shield": ["T001"]},
        "p1": {"hand": ["T001", "T002", "T004"],
               "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot750_discard_second_shown(rules):
    e = _setup(rules)
    _drive(e, [["T001", "T002"], ["T002"]])
    assert _defns(e, "graveyard", 1) == ["T002"]   # 選んだ1枚を捨てさせる
    # 見せて残った T001 と見せなかった T004、それに相手ターン開始のドロー1枚
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T001", "T004"]


def test_pilot750_discard_first_shown(rules):
    e = _setup(rules)
    _drive(e, [["T001", "T002"], ["T001"]])
    assert _defns(e, "graveyard", 1) == ["T001"]
    # 見せて残った T002 と見せなかった T004、それに相手ターン開始のドロー1枚
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T002", "T004"]
