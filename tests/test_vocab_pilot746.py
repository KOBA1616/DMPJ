"""第746弾パイロット: opponent_choice_branch（相手が破壊しなかった場合の分岐）。

実カード dmr05-058 ヤバスギル・ラップ（呪文）:
「バトルゾーンにある相手のクリーチャーを1体選ぶ。相手はそのクリーチャーを
破壊してもよい。相手が破壊しなかった場合、自分はクリーチャーを1体、
自分の手札または墓地からバトルゾーンに出してもよい」

rejects では「相手が破壊しなかった場合」という相手の選択に依存する分岐が
無いとされていたが、新語彙なしで書ける:
- 相手の任意は may の player: opp（may は決める人を player で指定できる）。
- 「破壊しなかった場合」は、対象がまだバトルゾーンに残っているかで判定
  する: if {exists: {ref: target}}。破壊されていれば対象の参照（ゾーンと
  世代）は失効し exists は偽になる。
- 出す先の選択は zone: [hand, graveyard] の複合ゾーン選択（既存）。

T1730 ヤバスギル型で検証する:
(1) 相手が破壊する: 対象は相手の墓地へ行き、自分のクリーチャーは出ない。
(2) 相手が破壊しない＋自分が出す: 対象は残り、手札のクリーチャーが出る。
(3) 相手が破壊しない＋自分が出さない: 何も出ない（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_DMR05_058 = {
    "id": "dmr05-058",
    "name": "ヤバスギル・ラップ",
    "types": ["spell"],
    "civs": ["darkness"],
    "cost": 4,
    "mana": 1,
    "text": "バトルゾーンにある相手のクリーチャーを１体選ぶ。相手はそのクリーチャーを破壊してもよい。相手が破壊しなかった場合、自分はクリーチャーを１体、自分の手札または墓地からバトルゾーンに出してもよい。",
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "target"},
        {"op": "may", "player": "opp", "body": [
            {"op": "move",
             "select": {"ref": "target", "count": 1},
             "to": "graveyard", "reason": "destroy"}]},
        {"op": "if", "cond": {"exists": {"ref": "target"}}, "then": [
            {"op": "may", "body": [
                {"op": "move",
                 "select": {"zone": ["hand", "graveyard"], "owner": "you",
                            "filter": {"types": ["creature"]}, "count": 1},
                 "to": "bz", "reason": "put"}]}]},
    ],
    "source": {"official": "dmr05-058", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot746_parse():
    parse_card(copy.deepcopy(FORM_DMR05_058), TABLES)
    parse_card(find(PROTO, "T1730"), TABLES)


def test_pilot746_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMR05_058)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot746_invalid_forms():
    bad = copy.deepcopy(FORM_DMR05_058)
    bad["spell"][2]["then"][0]["body"][0]["select"]["zone"] = ["hand", "moon"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMR05_058)
    bad["spell"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, may_script, pick_defns):
    s = e.s
    cast = False
    script = list(may_script)
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 0 and not cast \
                and "play:T1730" in keys:
            cast = True
            e.answer([keys.index("play:T1730")])
        elif kind == "yes_no":
            ans = script.pop(0) if script else "no"
            e.answer([keys.index(ans)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            idxs = []
            for want in pick_defns:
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
        if s.active == 1:
            return


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules):
    return scenario.build(rules, {
        "p0": {"hand": ["T1730", "T004"], "mana": ["T008"] * 4,
               "deck": ["T001"] * 8, "shield": ["T001"],
               "graveyard": ["T002"]},
        "p1": {"bz": ["T001"], "shield": ["T001"] * 3,
               "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot746_opponent_destroys(rules):
    e = _setup(rules)
    _drive(e, ["yes"], ["T001"])
    assert _bz(e, 1) == []                        # 対象は破壊された
    assert "T001" in _defns(e, "graveyard", 1)    # 相手の墓地へ
    assert _bz(e, 0) == []                        # 自分のクリーチャーは出ない
    assert "T004" in _defns(e, "hand", 0)


def test_pilot746_opponent_declines_you_put(rules):
    e = _setup(rules)
    _drive(e, ["no", "yes"], ["T001", "T004"])
    assert _bz(e, 1) == ["T001"]                  # 対象は残る
    assert "T004" in _bz(e, 0)                    # 手札から出した
    assert "T004" not in _defns(e, "hand", 0)


def test_pilot746_opponent_declines_you_decline(rules):
    e = _setup(rules)
    _drive(e, ["no", "no"], ["T001"])
    assert _bz(e, 1) == ["T001"]
    assert _bz(e, 0) == []                        # 出さない選択もできる
    assert "T004" in _defns(e, "hand", 0)
