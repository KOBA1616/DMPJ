"""第747弾パイロット: opponent_choice_branch（相手に二つの束から選ばせる）。

実カード dmrp02-012 東大センセー:
「このクリーチャーがバトルゾーンに出た時、自分の山札の上から3枚を見て、
そのうちの1枚を見せる。見せた1枚か見せなかった2枚のどちらかを相手に
選ばせる。選ばれた方を自分の手札に加え、残りを墓地に置く」

rejects では「相手に選ばせる」という相手の選択が無いとされていたが、
新語彙なしで書ける:
- 山札の上から3枚は choose {from_top: 3, look: true, count: all} で
  as: pile に束ね、そのうち1枚を choose {ref: pile, count: 1} で
  as: shown に束ねる（第452弾で確立した参照束の部分選択）。
- 相手の二択は may の player: opp で表す。本文（yes）が「見せた1枚」、
  else（no）が「見せなかった2枚」に対応する。
- 「残り」は、先に shown を移動して世代を変えてから move {ref: pile}
  とすることで、まだ山札に残っている2枚だけを指す（第777弾の形）。

T1731 東大センセー型で検証する:
(1) 相手が見せた1枚を選ぶ: shown が手札へ、残り2枚が墓地へ。
(2) 相手が見せなかった2枚を選ぶ: 残り2枚が手札へ、shown が墓地へ。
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
         "select": {"zone": "deck", "owner": "you", "from_top": 3,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "choose",
         "select": {"ref": "pile", "count": 1},
         "as": "shown"},
        {"op": "may", "player": "opp", "label": "見せた1枚を選ぶ",
         "body": [
             {"op": "move",
              "select": {"ref": "shown", "count": "all"},
              "to": "hand", "reason": "put"},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "graveyard", "reason": "put"}],
         "else": [
             {"op": "move",
              "select": {"ref": "shown", "count": "all"},
              "to": "graveyard", "reason": "put"},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "hand", "reason": "put"}]},
    ],
}

FORM_DMRP02_012 = {
    "id": "dmrp02-012",
    "name": "東大センセー",
    "types": ["creature"],
    "civs": ["zero"],
    "cost": 4,
    "power": 3000,
    "races": ["ジョーカーズ"],
    "mana": 1,
    "text": "このクリーチャーがバトルゾーンに出た時、自分の山札の上から３枚を見て、そのうちの１枚を見せる。見せた１枚か見せなかった２枚のどちらかを相手に選ばせる。選ばれた方を自分の手札に加え、残りを墓地に置く。",
    "abilities": [_ABILITY],
    "source": {"official": "dmrp02-012", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot747_parse():
    parse_card(copy.deepcopy(FORM_DMRP02_012), TABLES)
    parse_card(find(PROTO, "T1731"), TABLES)


def test_pilot747_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMRP02_012)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot747_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP02_012)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMRP02_012)
    bad["abilities"][0]["effect"][2]["body"][0]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, opponent_answer):
    s = e.s
    played = False
    answered = False
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 0 and not played \
                and "play:T1731" in keys:
            played = True
            e.answer([keys.index("play:T1731")])
        elif kind == "yes_no" and not answered:
            answered = True
            e.answer([keys.index(opponent_answer)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            idxs = []
            for i, o in enumerate(opts):
                if "cid" in o and e.s.cards[o["cid"]].defn == "T004" \
                        and len(idxs) < d["max"]:
                    idxs.append(i)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.active == 1:
            return


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _setup(rules):
    # 山札指定は末尾が上: 上から T001、T004、T002 の順に見る
    return scenario.build(rules, {
        "p0": {"hand": ["T1731"], "mana": ["T423"] * 4,
               "deck": ["T008", "T008", "T002", "T004", "T001"],
               "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot747_opponent_chooses_shown(rules):
    e = _setup(rules)
    _drive(e, "yes")
    assert sorted(_defns(e, "hand")) == ["T004"]          # 見せた1枚が手札へ
    assert sorted(_defns(e, "graveyard")) == ["T001", "T002"]  # 残りは墓地へ
    assert len(_defns(e, "deck")) == 22  # 山札は25枚に補充され、上3枚が抜けた


def test_pilot747_opponent_chooses_rest(rules):
    e = _setup(rules)
    _drive(e, "no")
    assert sorted(_defns(e, "hand")) == ["T001", "T002"]  # 見せなかった2枚が手札へ
    assert _defns(e, "graveyard") == ["T004"]             # 見せた1枚は墓地へ
    assert len(_defns(e, "deck")) == 22  # 山札は25枚に補充され、上3枚が抜けた
