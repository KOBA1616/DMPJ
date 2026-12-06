"""第751弾パイロット: conditional_resummon（手札に戻したカードが条件に合えば出し直す）。

実カード dmr23-013 チューン・アゲイン:
「バトルゾーンにあるカードを1枚選び、持ち主の手札に戻す。そのカードが
自分の水の進化ではないソニック・コマンドなら、それを手札から
バトルゾーンに出してもよい」

rejects では「戻したカードへの条件つき再配置」が無いとされていたが、
新語彙なしで書ける:
- バウンスは choose {zone: bz, owner: any, count: 1} で as: target に
  束ね、move {ref: target, to: hand, reason: put}（手札は持ち主の手札。
  owner を略すと自分の場だけが候補になり、相手のカードを選べない）。
  move の as: moved で移動後のオブジェクトを束ね直す（第778弾の形）。
- 条件は「戻したカードが自分の手札にあるか」で判定する。ref 経路の
  selector は owner を見ないため、自分の手札側を zone: hand,
  owner: you の selector で引き、filter に civs: [water] /
  race_has: ソニック・コマンド / evolution: false に加えて
  name: {name_of: moved} を重ねて、戻したカード本人を指す。
- 出し直しは may の同じ selector の move {to: bz, reason: put}。

T1735 チューン・アゲイン型＋ T1736 試験用水ソニックで検証する:
(1) 自分の水ソニックを戻す＋出す: バトルゾーンに戻る。
(2) 自分の水ソニックを戻す＋出さない: 手札に残る（対照）。
(3) 相手の水ソニックを戻す: 相手の手札に行き、出し直しは起きない。
(4) 自分の対象外カード（自然）を戻す: 手札に残り、出し直しは起きない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_SPELL = [
    {"op": "choose",
     "select": {"zone": "bz", "owner": "any", "count": 1},
     "as": "target"},
    {"op": "move",
     "select": {"ref": "target", "count": "all"},
     "to": "hand", "reason": "put", "as": "moved"},
    {"op": "if",
     "cond": {"exists": {"zone": "hand", "owner": "you",
                         "filter": {"civs": ["water"],
                                    "race_has": "ソニック・コマンド",
                                    "evolution": False,
                                    "name": {"name_of": "moved"}}}},
     "then": [
         {"op": "may", "body": [
             {"op": "move",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"civs": ["water"],
                                    "race_has": "ソニック・コマンド",
                                    "evolution": False,
                                    "name": {"name_of": "moved"}},
                         "count": 1},
              "to": "bz", "reason": "put"}]}]},
]

FORM_DMR23_013 = {
    "id": "dmr23-013",
    "name": "チューン・アゲイン",
    "types": ["spell"],
    "civs": ["water"],
    "cost": 5,
    "mana": 1,
    "keywords": ["s_trigger"],
    "text": "S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい）\nバトルゾーンにあるカードを１枚選び、持ち主の手札に戻す。そのカードが自分の水の進化ではないソニック・コマンドなら、それを手札からバトルゾーンに出してもよい。",
    "spell": _SPELL,
    "source": {"official": "dmr23-013", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot751_parse():
    parse_card(copy.deepcopy(FORM_DMR23_013), TABLES)
    parse_card(find(PROTO, "T1735"), TABLES)
    parse_card(find(PROTO, "T1736"), TABLES)


def test_pilot751_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMR23_013)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot751_invalid_forms():
    bad = copy.deepcopy(FORM_DMR23_013)
    bad["spell"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMR23_013)
    bad["spell"][1]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, target_defn, may_answer=None):
    s = e.s
    cast = False
    may_done = False
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 0 and not cast \
                and "play:T1735" in keys:
            cast = True
            e.answer([keys.index("play:T1735")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no" and may_answer is not None and not may_done:
            may_done = True
            e.answer([keys.index(may_answer)])
        elif kind == "choose_cards":
            idxs = []
            for i, o in enumerate(opts):
                if "cid" in o and e.s.cards[o["cid"]].defn == target_defn \
                        and len(idxs) < d["max"]:
                    idxs.append(i)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if cast and s.active == 1:
            return


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules, p0_bz, p1_bz):
    return scenario.build(rules, {
        "p0": {"hand": ["T1735"], "mana": ["T003"] * 5, "bz": p0_bz,
               "deck": ["T001"] * 8, "shield": ["T001"]},
        "p1": {"bz": p1_bz, "shield": ["T001"] * 3,
               "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot751_own_sonic_bounce_and_put(rules):
    e = _setup(rules, ["T1736"], [])
    _drive(e, "T1736", may_answer="yes")
    assert _bz(e, 0) == ["T1736"]              # 戻して出し直した
    assert "T1736" not in _defns(e, "hand", 0)


def test_pilot751_own_sonic_bounce_decline(rules):
    e = _setup(rules, ["T1736"], [])
    _drive(e, "T1736", may_answer="no")
    assert _bz(e, 0) == []                     # 出し直さない選択もできる
    assert "T1736" in _defns(e, "hand", 0)


def test_pilot751_opponent_sonic_bounce_no_put(rules):
    e = _setup(rules, [], ["T1736"])
    _drive(e, "T1736", may_answer="yes")
    assert _bz(e, 1) == []                     # 相手の場からは離れる
    assert "T1736" in _defns(e, "hand", 1)     # 持ち主の手札へ
    assert _bz(e, 0) == []                     # 自分の場には出ない


def test_pilot751_own_nonmatching_bounce_no_put(rules):
    e = _setup(rules, ["T002"], [])
    _drive(e, "T002", may_answer="yes")
    assert _bz(e, 0) == []
    assert "T002" in _defns(e, "hand", 0)      # 対象外は手札に残る
