"""第755弾パイロット: dynamic_name_reference_filter（墓地に置いたクリーチャーと同じ名前を山札から出す）。

実カード dmx22b-056 双流星キリン・レガシー:
「メテオバーン―自分の進化ではない多色クリーチャーを召喚した時、
このクリーチャーの下に重ねたカードを1枚墓地に置いてもよい。
そうしたら、自分の山札を見る。その中から、墓地に置いたクリーチャーと
同じ名前のクリーチャーを1体、バトルゾーンに出してもよい。
その後、山札をシャッフルする」

rejects では旧形式の行で「墓地に置いたクリーチャーと同じ名前」という
動的な名前参照が無いとされていたが、新語彙なしで書ける:
- 誘発は when {event: summon, subject: {owner: you, filter:
  {types: [creature], evolution: false, multicolor: true}}}。
- メテオバーンの核は確立形（dm19-007）: may の body に
  move {select: {under_of: self, count: 1}, to: graveyard,
  reason: put, as: paid} ＋ if {exists: {ref: paid}}。
- 同じ名前は、山札を choose {look: true, count: all} で as: pile に
  束ね、move の filter に name: {name_of: paid}（第140弾）。
  出すのは任意なので内側も may にする。その後 shuffle。
- 進化Vは evolve_from のフィルタのリスト（多色クリーチャー×2。
  dm24-007 の確立形）。「マナゾーンに置く時タップして置く」は
  多色カードの規則（405.1）で自動的に満たされるため書かない。

T1740 キリン型で検証する。進化元は多色の T415 を2体、誘発役は
進化ではない多色の T792:
(1) T792 を召喚し、メテオバーンで下の T415 を墓地に置く →
    山札の同名 T415 が出て、下は1枚になり、墓地に T415 が行く。
(2) メテオバーンを使わない → 下は2枚のままで何も出ない（対照）。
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
                                    "evolution": False,
                                    "multicolor": True}}},
    "effect": [
        {"op": "may", "body": [
            {"op": "move",
             "select": {"under_of": "self", "count": 1},
             "to": "graveyard", "reason": "put", "as": "paid"},
            {"op": "if", "cond": {"exists": {"ref": "paid"}}, "then": [
                {"op": "choose",
                 "select": {"zone": "deck", "owner": "you", "look": True,
                            "count": "all"},
                 "as": "pile"},
                {"op": "may", "body": [
                    {"op": "move",
                     "select": {"ref": "pile",
                                "filter": {"types": ["creature"],
                                           "name": {"name_of": "paid"}},
                                "count": 1},
                     "to": "bz", "reason": "put"}]},
                {"op": "shuffle", "player": "you"},
            ]},
        ]},
    ],
}

FORM_DMX22B_056 = {
    "id": "dmx22b-056",
    "name": "双流星キリン・レガシー",
    "types": ["creature", "evolution"],
    "civs": ["water", "fire", "nature"],
    "cost": 5,
    "power": 12000,
    "races": ["フェニックス"],
    "evolve_from": [{"types": ["creature"], "multicolor": True},
                    {"types": ["creature"], "multicolor": True}],
    "mana": 1,
    "keywords": ["double_breaker"],
    "text": "マナゾーンに置く時、このカードはタップして置く。\n進化V―自分の多色クリーチャー２体の上に置く。\nＷ・ブレイカー\nメテオバーン―自分の進化ではない多色クリーチャーを召喚した時、このクリーチャーの下に重ねたカードを１枚墓地に置いてもよい。そうしたら、自分の山札を見る。その中から、墓地に置いたクリーチャーと同じ名前のクリーチャーを１体、バトルゾーンに出してもよい。その後、山札をシャッフルする。",
    "abilities": [_ABILITY],
    "source": {"official": "dmx22b-056", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot755_parse():
    parse_card(copy.deepcopy(FORM_DMX22B_056), TABLES)
    parse_card(find(PROTO, "T1740"), TABLES)


def test_pilot755_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMX22B_056)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot755_invalid_forms():
    bad = copy.deepcopy(FORM_DMX22B_056)
    bad["abilities"][0]["effect"][0]["body"][1]["then"][0]["select"]["zone"] \
        = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMX22B_056)
    bad["evolve_from"] = [{"types": ["creature"], "multicolor": True}]
    parse_card(bad, TABLES)  # 1枚でも定義としては通る（テキストとの一致は別）


def _drive(e, may_script):
    s = e.s
    script = list(may_script)
    played = set()
    for _ in range(900):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 0:
            hit = None
            for want in ("T1740", "T792"):
                if want not in played and f"play:{want}" in keys:
                    hit = want
                    break
            if hit:
                played.add(hit)
                e.answer([keys.index(f"play:{hit}")])
                continue
        if kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            ans = script.pop(0) if script else "no"
            e.answer([keys.index(ans)])
        elif kind == "choose_cards":
            idxs = []
            for i, o in enumerate(opts):
                if "cid" in o and e.s.cards[o["cid"]].defn == "T415" \
                        and len(idxs) < d["max"]:
                    idxs.append(i)
            if len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if len(played) == 2 and s.turn >= 5:
            return


def _bz(e, p):
    # 進化元のカードもゾーンの並びに残るため、一番上のカードだけを見る
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p and e.s.cards[c].top_of < 0]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _under_len(e):
    for c in e.s.zones["bz"][0]:
        if e.s.cards[c].defn == "T1740":
            return len(e.s.cards[c].under)
    return None


def _setup(rules):
    # 山札指定は末尾が上。同名の T415 が誘発前に引かれないよう、
    # 上3枚は T002 で埋める
    return scenario.build(rules, {
        "p0": {"bz": ["T415", "T415"], "hand": ["T1740", "T792"],
               "mana": ["T415", "T1345", "T001", "T004",
                        "T008", "T003", "T002", "T008"],
               "deck": ["T415", "T002", "T002", "T002"],
               "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot755_meteor_burn_puts_same_name(rules):
    e = _setup(rules)
    _drive(e, ["yes", "yes"])
    assert "T415" in _bz(e, 0)                # 山札の同名が出た
    assert _under_len(e) == 1                 # 下は1枚減った
    assert _defns(e, "graveyard", 0) == ["T415"]  # 置いた1枚は墓地へ


def test_pilot755_meteor_burn_decline(rules):
    e = _setup(rules)
    _drive(e, ["no"])
    assert "T415" not in _bz(e, 0)            # 何も出ない
    assert _under_len(e) == 2                 # 下は2枚のまま
    assert _defns(e, "graveyard", 0) == []
