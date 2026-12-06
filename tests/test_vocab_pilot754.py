"""第754弾パイロット: dynamic_name_reference_filter（召喚したクリーチャーと同じ名前を山札から出す）。

実カード dmx19-s39 神羅パンゲア・ムーン:
「自分のターンに、進化ではないクリーチャーを召喚した時、自分の山札を
見る。その中から、そのクリーチャーと同じ名前のカードを好きな枚数選び、
バトルゾーンに出してもよい。その後、山札をシャッフルする」

rejects では旧形式の行で「そのクリーチャーと同じ名前」という動的な
名前参照が無いとされていたが、新語彙なしで書ける:
- 誘発は when {event: summon, subject: {owner: you, filter:
  {types: [creature], evolution: false}}} ＋ if {is_turn: you}
  （「自分のターンに」「進化ではない」）。
- 山札を見るは choose {zone: deck, owner: you, look: true,
  count: all} で as: pile に束ね、同じ名前は move の filter に
  name: {name_of: event.subject}（第776弾の確立形。event.subject は
  召喚されたクリーチャー）。「好きな枚数」は count: any。
- その後のシャッフルは shuffle {player: you}。
- 究極進化は types [creature, evolution] ＋ evolve_from
  {types: [evolution]}、T・ブレイカーは keyword triple_breaker
  （神羅サンダー・ムーンの確立形）。

T1739 パンゲア型で検証する:
(1) 自分のターンに T001 を召喚 → 山札の同名 T001 を2枚出せる。
(2) 違う名前の T004 を召喚 → 山札に同名が無く何も出ない（対照）。
(3) 相手のターンに相手が召喚 → 誘発しない（対照）。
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
    "when": {"event": "summon",
             "subject": {"owner": "you",
                         "filter": {"types": ["creature"],
                                    "evolution": False}}},
    "if": {"is_turn": "you"},
    "effect": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "look": True,
                    "count": "all"},
         "as": "pile"},
        {"op": "move",
         "select": {"ref": "pile",
                    "filter": {"name": {"name_of": "event.subject"}},
                    "count": "any"},
         "to": "bz", "reason": "put"},
        {"op": "shuffle", "player": "you"},
    ],
}

FORM_DMX19_S39 = {
    "id": "dmx19-s39",
    "name": "神羅パンゲア・ムーン",
    "types": ["creature", "evolution"],
    "civs": ["nature"],
    "cost": 8,
    "power": 14000,
    "races": ["ルナティック・エンペラー", "ガイア・コマンド"],
    "evolve_from": {"types": ["evolution"]},
    "mana": 1,
    "keywords": ["triple_breaker"],
    "text": "究極進化：進化クリーチャー１体の上に置く。\nT・ブレイカー\n自分のターンに、進化ではないクリーチャーを召喚した時、自分の山札を見る。その中から、そのクリーチャーと同じ名前のカードを好きな枚数選び、バトルゾーンに出してもよい。その後、山札をシャッフルする。",
    "abilities": [_ABILITY],
    "source": {"official": "dmx19-s39", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot754_parse():
    parse_card(copy.deepcopy(FORM_DMX19_S39), TABLES)
    parse_card(find(PROTO, "T1739"), TABLES)


def test_pilot754_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMX19_S39)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot754_invalid_forms():
    bad = copy.deepcopy(FORM_DMX19_S39)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMX19_S39)
    bad["abilities"][0]["effect"][1]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, plays, pick_count=0):
    """plays は {player: defn} の召喚指示。move の選択では同名を
    pick_count 枚まで選ぶ。"""
    s = e.s
    done = set()
    for _ in range(600):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        want = plays.get(d["player"])
        if kind == "main" and want and d["player"] not in done \
                and f"play:{want}" in keys:
            done.add(d["player"])
            e.answer([keys.index(f"play:{want}")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            idxs = []
            for i, o in enumerate(opts):
                if "cid" in o and len(idxs) < min(pick_count, d["max"]):
                    idxs.append(i)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if len(done) == len(plays) and s.turn >= 4:
            return


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def test_pilot754_summon_puts_same_name_from_deck(rules):
    e = scenario.build(rules, {
        "p0": {"bz": ["T1739"], "hand": ["T001"], "mana": ["T001"] * 4,
               "deck": ["T002", "T004"], "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    _drive(e, {0: "T001"}, pick_count=2)
    bz = _bz(e, 0)
    assert bz.count("T001") == 3              # 召喚した1体＋山札から2枚
    assert "T1739" in bz


def test_pilot754_summon_other_name_puts_nothing(rules):
    e = scenario.build(rules, {
        "p0": {"bz": ["T1739"], "hand": ["T004"],
               "mana": ["T001", "T001", "T004"],
               "deck": ["T002", "T008"], "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    _drive(e, {0: "T004"}, pick_count=2)
    bz = _bz(e, 0)
    assert bz.count("T004") == 1              # 召喚した1体だけ
    assert "T001" not in bz                   # 同名が山札に無いので出ない


def test_pilot754_opponent_summon_no_trigger(rules):
    e = scenario.build(rules, {
        "p0": {"bz": ["T1739"], "deck": ["T002", "T004"],
               "shield": ["T001"]},
        "p1": {"hand": ["T001"], "mana": ["T001"] * 2,
               "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    _drive(e, {1: "T001"}, pick_count=2)
    assert _bz(e, 0) == ["T1739"]             # 相手の召喚では誘発しない
    assert _bz(e, 1) == ["T001"]
