"""第757弾: majibomber（マジボンバー。partial に既存の確立形が入っており、
キーワード自体の申告だけが残っていたカード）。

- T1742 タイヨー型: 攻撃時 may で、手札または山札の上1枚から
  コスト5以下の進化ではないクリーチャーを1体出す（dm26rp3-024 の
  ルール変換と同じ確立形: select の zone を [hand, deck] にし
  from_top: 1 を付ける）。手札2枚以下なら自分の光/火クリーチャー
  すべてにスピードアタッカーを与える静的も含む。
- 実挙動: (1) 召喚したターンに手札0枚でスピードアタッカーを得て
  攻撃でき、マジボンバーで山札の上の T001 を出す。
  (2) 使わない対照: 何も出ない。
  (3) 山札の上が進化クリーチャー（候補外）なら手札から出す。
"""
import copy
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_MAJIBOMBER = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": "self"},
    "effect": [
        {"op": "may",
         "body": [
             {"op": "move",
              "select": {"zone": ["hand", "deck"], "from_top": 1,
                         "owner": "you",
                         "filter": {"types": ["creature"],
                                    "not_types": ["evolution"],
                                    "cost_le": 5},
                         "count": 1},
              "to": "bz", "reason": "put"}]}]}

FORM_DMEX14_S03 = {
    "id": "dmex14-s03",
    "name": "超救命主 タイヨー",
    "types": ["creature"],
    "civs": ["light", "fire"],
    "cost": 5,
    "power": 5500,
    "races": ["エンジェル・コマンド", "チームボンバー", "スペシャルズ"],
    "mana": 1,
    "abilities": [
        _MAJIBOMBER,
        {"kind": "static",
         "if": {"cmp": [{"count": {"zone": "hand", "owner": "you"}},
                        "<=", 2]},
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"],
                                "civs": ["light", "fire"]}},
         "mod": {"grant": ["speed_attacker"]}},
        {"kind": "replace",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["light", "fire"],
                                         "cost_le": 5,
                                         "evolution": False}}},
         "instead": [
             {"op": "move",
              "select": {"ref": "subject", "count": 1},
              "to": "shield", "reason": "charge", "face_up": True}]},
    ],
    "source": {"official": "dmex14-s03", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot757_parse(rules):
    parse_card(copy.deepcopy(FORM_DMEX14_S03), TABLES)
    parse_card(find(PROTO, "T1742"), TABLES)


def test_pilot757_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMEX14_S03)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot757_invalid_forms():
    bad = copy.deepcopy(FORM_DMEX14_S03)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["zone"] = \
        ["hand", "moon"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, deck, hand):
    # 多色カードの支払いは全文明のマナが要る（need は文明の集合）。
    # 光は T004、火は T1345 でまかなう（単色なのでタップ状態で置かれない）
    return scenario.build(rules, {
        "p0": {"deck": deck, "hand": hand,
               "mana": ["T004", "T1345", "T001", "T001", "T001"],
               "shield": ["T002"]},
        "p1": {"deck": ["T002"] * 20, "shield": ["T002", "T002"]},
        "seed": 5})


def _bz_tops(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p and e.s.cards[c].top_of < 0]


def _drive_to_attack(e, may_answers, want_defn):
    """T1742 を召喚し、攻撃してマジボンバーを処理する。
    攻撃の選択肢に T1742 があったかを返す。"""
    s = e.s
    script = list(may_answers)
    attacked = False
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            break
        keys = [o.get("key") for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            if "play:T1742" in keys:
                e.answer([keys.index("play:T1742")])
                continue
        if d["kind"] == "attack" and d["player"] == 0:
            if "attack:T1742:player" in keys:
                attacked = True
                e.answer([keys.index("attack:T1742:player")])
                continue
            if attacked:
                break
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "yes_no":
            ans = script.pop(0) if script else "no"
            e.answer([keys.index(ans) if ans in keys else 0])
        elif d["kind"] == "choose_cards":
            idxs = []
            for j, o in enumerate(d["options"]):
                if ("cid" in o and s.cards[o["cid"]].defn == want_defn
                        and len(idxs) < d["max"]):
                    idxs.append(j)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and s.turn >= 2:
            break
    return attacked


def test_pilot757_majibomber_from_deck_top(rules):
    # 山札指定は末尾が上: 上は T001（コスト2のクリーチャー）
    e = _setup(rules, ["T002", "T002", "T001"], ["T1742"])
    attacked = _drive_to_attack(e, ["yes"], "T001")
    assert attacked                       # 手札0枚でSAを得て攻撃できた
    assert "T001" in _bz_tops(e, 0)       # 山札の上から出た


def test_pilot757_majibomber_decline(rules):
    e = _setup(rules, ["T002", "T002", "T001"], ["T1742"])
    attacked = _drive_to_attack(e, ["no"], "T001")
    assert attacked
    assert "T001" not in _bz_tops(e, 0)   # 使わなければ出ない


def test_pilot757_majibomber_from_hand(rules):
    # 山札の上は進化クリーチャー T1740（候補外）。手札の T004 を出す
    e = _setup(rules, ["T002", "T002", "T1740"], ["T1742", "T004"])
    attacked = _drive_to_attack(e, ["yes"], "T004")
    assert attacked
    assert "T004" in _bz_tops(e, 0)
