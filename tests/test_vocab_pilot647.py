"""語彙パイロット第647弾: reveal_until（count 3）
（《エンペラー・キリコ》の出た時「自分の他のクリーチャーをす
べて、好きな順序で山札の下に置く。その後、自分の山札の上から、
進化ではないクリーチャーが３体出るまでカードを表向きにする。
その３体を出し、山札をシャッフルする」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 進化元は evolve_from {any_of: [{race_has: サイバー},
  {races: [オリジン]}]}（同じ「サイバーまたはオリジン」文面の
  既存カードと同型。race_has は部分一致でサイバー系種族を拾い、
  races は積集合判定でオリジンを拾う）。
- 「自分の他のクリーチャーすべて」は move の select に
  exclude: {ref: self} を付けた count: all（dm24bd6-035 の
  modify と同型）。行き先は to: deck position: bottom
  order: choose reason: put（好きな順序で山札の下に置く。
  order_cards の諮問が出る）。
- 3体までの公開は reveal_until {filter: {types: [creature],
  evolution: false}, count: 3, as: hit, rest_as: rest}（第
  644弾の reveal_until と同型で count だけ 3。公開したカード
  は山札に残る）。hit は move {ref: hit, count: all} to: bz
  reason: put で出し、rest は山札に残したまま op: shuffle
  で山札をシャッフルする。
- T1572 キリコ型: dm24ex2-chog03 と同形。踏み台は T552（オ
  リジン、能力なし＝進化元）、T001・T053（能力なし＝戻す側の
  他のクリーチャー）、T1062（マジック・サイバーロード、能力
  なし）・T004（ブロッカーのみ）・T1482（サイバー・ウイルス、
  能力なし）＝山札の上の公開対象。rest 役は T003（呪文）。山札
  の指定順序は逆順でトップになる（第643弾の教訓と同型）。
  マナは水の T1482×8（コスト8の支払いは1通りしかないため
  pay_mana 決定自体が出ない）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1572 = ("進化：サイバーまたはオリジンの、クリーチャー１体"
             "の上に置く。\nT・ブレイカー\nこのクリーチャーが"
             "出た時、自分の他のクリーチャーをすべて、好きな順序"
             "で山札の下に置く。その後、自分の山札の上から、進化"
             "ではないクリーチャーが３体出るまでカードを表向きに"
             "する。その３体を出し、山札をシャッフルする。")

FORM_1572 = {
    "id": "T1572", "name": "T1572 キリコ型",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 8, "power": 13000,
    "races": ["サイバーロード", "オリジン"],
    "mana": 1, "text": TEXT_1572,
    "keywords": ["triple_breaker"],
    "evolve_from": {
        "any_of": [
            {"race_has": "サイバー"},
            {"races": ["オリジン"]},
        ],
    },
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "exclude": {"ref": "self"},
                         "count": "all"},
              "to": "deck", "position": "bottom",
              "order": "choose", "reason": "put"},
             {"op": "reveal_until",
              "filter": {"types": ["creature"], "evolution": False},
              "count": 3, "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "shuffle"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot647_parse_and_skeleton():
    d = find(PROTO, "T1572")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1572
    parse_card(d, TABLES)


def test_pilot647_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1572)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot647_invalid_forms():
    bad = copy.deepcopy(FORM_1572)
    bad["abilities"][0]["effect"][1]["count"] = "three"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    if zone == "bz":
        return any(e.s.cards[c].defn == defn
                   and e.s.cards[c].owner == player
                   for c in e.zlist(zone, player))
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_top_defns(e, player):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _setup(rules, evo_source, deck):
    return setup(rules,
                 {"hand": ["T1572"], "mana": ["T1482"] * 8,
                  "bz": [evo_source, "T001", "T053"],
                  "shield": ["T001"] * 5, "deck": deck},
                 {"shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def _drive_play(rules, evo_source, deck):
    """T1572 を進化で出し、CIP が解決するまで進める。進化元の
    choose_cards は [0]、order_cards は提示順で答える。"""
    e = _setup(rules, evo_source, deck)
    played = False
    saw_order = False
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d["player"] == 0:
            if "play:T1572" in keys:
                e.answer([keys.index("play:T1572")])
                played = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "order_cards":
            saw_order = True
            e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        # 3体の hit がバトルゾーンに出たら止める
        if played and len(_bz_top_defns(e, 0)) >= 4:
            break
    return e, played, saw_order


def test_pilot647_reveal_three_and_put_out(rules):
    """出た時: 他のクリーチャー（T001・T053）が山札の下へ行き、
    山札の上から T1062→T003（rest）→T004→T1482 と公開して
    3体を出し、山札をシャッフルする。"""
    e, played, saw_order = _drive_play(
        rules, "T552", ["T1482", "T004", "T003", "T1062"])
    assert played
    assert saw_order
    assert sorted(_bz_top_defns(e, 0)) == \
        ["T004", "T1062", "T1482", "T1572"]
    # 進化元 T552 は T1572 の下に1枚だけ
    assert len(e.s.cards[_bz_cid(e, 0, "T1572")].under) == 1
    assert e.s.cards[
        e.s.cards[_bz_cid(e, 0, "T1572")].under[0]].defn == "T552"
    # 戻した側は山札にいる（T053 は他に無く、T001 は filler と区別が付かないため T053 で見る）
    assert _in_zone(e, "deck", 0, "T053")
    assert not _in_zone(e, "bz", 0, "T001")
    assert not _in_zone(e, "bz", 0, "T053")
    # rest の T003 は山札に残る
    assert _in_zone(e, "deck", 0, "T003")
    # 山札の枚数: filler 20枚＋指定4枚＋戻した2枚－出した3枚＝23枚
    assert len(e.zlist("deck", 0)) == 23


def test_pilot647_evolve_from_cyber(rules):
    """対照: 進化元がサイバー（T1482）でも出せる。"""
    e, played, saw_order = _drive_play(
        rules, "T1482", ["T1095", "T004", "T003", "T1062"])
    assert played
    assert saw_order
    assert sorted(_bz_top_defns(e, 0)) == \
        ["T004", "T1062", "T1095", "T1572"]
    assert e.s.cards[
        e.s.cards[_bz_cid(e, 0, "T1572")].under[0]].defn == "T1482"
    assert _in_zone(e, "deck", 0, "T053")
    assert _in_zone(e, "deck", 0, "T003")
    assert len(e.zlist("deck", 0)) == 23


def test_pilot647_no_evo_source_cannot_play(rules):
    """対照: 進化元（サイバー／オリジン）が無ければ出せない。
    出せるカードが無いと main 決定自体が省略されるため（第635
    弾の教訓）、ターン1の最初の attack 決定までに main 決定が
    一度も出ないことで確認する。"""
    e = setup(rules,
              {"hand": ["T1572"], "mana": ["T1482"] * 8,
               "bz": ["T001", "T053"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_main = False
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main":
            saw_main = True
        if kind == "attack" and d["player"] == 0 and e.s.turn == 1:
            break
        if kind == "main" and d["player"] == 0:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert not saw_main
    assert not _in_zone(e, "bz", 0, "T1572")
