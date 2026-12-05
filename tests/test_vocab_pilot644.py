"""語彙パイロット第644弾: reveal_until_named
（《激竜ガイアール・Ｂ》の出た時「名前に≪ボルシャック≫とある
進化ではないクリーチャーが出るまで、自分の山札の上からカード
を表向きにする。そのクリーチャーをバトルゾーンに出し、表向きに
した残りのカードを自分の墓地に置く」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 進化元は evolve_from {name_has: ボルシャック, types:
  [creature]}（dm35-s01 等の先例と同型。name_has はカード名
  への部分一致）。
- 「進化ではない」は filter キー {evolution: false}
  （dmsim/engine/selectors.py の filter_match が持つ。
  FILTER_KEYS に含まれる）。
- 名前で止める公開は reveal_until {filter: {types:
  [creature], evolution: false, name_has: ボルシャック},
  as: hit, rest_as: rest}（第503弾と同型。name_has は
  FILTER_KEYS の一員で reveal_until の filter にそのまま
  書ける。公開したカードは山札に残るため行き先は後続の op
  が決める）＋move {ref: hit, count: all, to: bz, reason: put}
  ＋move {ref: rest, count: all, to: graveyard, reason: put}
  （第643弾と同型）。
- T1569 ガイアール型: dmex08-029 と同形。踏み台は T924
  （試験用ボルシャック・子竜。能力なし、進化ではない
  クリーチャーで名前にボルシャックを含む）。進化の出し方は
  play:T1569 の後、進化元を選ぶ choose_cards が来る（[0] で
  唯一の適格な T924 を選ぶ）。山札の指定順序は逆順でトップに
  なる（第643弾の教訓と同型）。トップを [T003, T924] にする
  には deck を ["T924", "T003"] と書く。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1569 = ("進化：自分の、名前に≪ボルシャック≫とあるクリーチャー"
             "１体の上に置く。\nW・ブレイカー（このクリーチャーは"
             "シールドを２つブレイクする）\nこのクリーチャーがバトル"
             "ゾーンに出た時、名前に≪ボルシャック≫とある進化では"
             "ないクリーチャーが出るまで、自分の山札の上からカードを"
             "表向きにする。そのクリーチャーをバトルゾーンに出し、"
             "表向きにした残りのカードを自分の墓地に置く。")

FORM_1569 = {
    "id": "T1569", "name": "T1569 ガイアール型",
    "types": ["creature", "evolution"], "civs": ["fire"],
    "cost": 7, "power": 6000,
    "races": ["レッド・コマンド・ドラゴン", "ハンター"],
    "mana": 1, "text": TEXT_1569,
    "keywords": ["double_breaker"],
    "evolve_from": {"name_has": "ボルシャック",
                    "types": ["creature"]},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "reveal_until",
              "filter": {"types": ["creature"], "evolution": False,
                         "name_has": "ボルシャック"},
              "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot644_parse_and_skeleton():
    d = find(PROTO, "T1569")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1569
    parse_card(d, TABLES)


def test_pilot644_form_matches_json_schema():
    import copy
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1569)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot644_invalid_forms():
    bad = {**FORM_1569,
           "abilities": [{**FORM_1569["abilities"][0],
                          "effect": [{**FORM_1569["abilities"][0]
                                      ["effect"][0], "as": 5}]}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, play=None, stop=None, limit=600):
    """charge は pass。play が指定されればターン1の main で
    そのカードを出す。進化元の choose_cards は [0] で選ぶ。"""
    state = {"played": False}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and play is not None \
                and not state["played"] and play in keys:
            state["played"] = True
            e.answer([keys.index(play)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _bz_top_defns(e, player):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


def _setup_evo(rules, deck):
    return setup(rules,
                 {"hand": ["T1569"], "mana": ["T143"] * 7,
                  "bz": ["T924"], "shield": ["T001"] * 5,
                  "deck": deck},
                 {"shield": ["T001"] * 5},
                 filler="T001")


def test_pilot644_reveals_named_and_puts_to_bz(rules):
    """出た時: 山札の上から T003（rest）→T924（hit、ボルシャック）
    と公開し、T924 をバトルゾーンに出し、T003 を墓地に置く。
    進化元の T924 は T1569 の下に入る。"""
    e = _setup_evo(rules, ["T924", "T003"])
    st = _drive(e, play="play:T1569",
                stop=lambda e: _in_zone(e, "graveyard", 0, "T003"))
    assert st["played"]
    assert _bz_top_defns(e, 0) == ["T1569", "T924"] \
        or sorted(_bz_top_defns(e, 0)) == ["T1569", "T924"]
    assert _in_zone(e, "graveyard", 0, "T003")
    assert "T924" not in _zone_defns(e, "deck", 0)
    assert "T003" not in _zone_defns(e, "deck", 0)
    # 進化元は T1569 の下に1枚だけ
    assert len(e.s.cards[_bz_cid(e, 0, "T1569")].under) == 1


def test_pilot644_hit_on_top_no_rest(rules):
    """対照: 山札の上がすぐボルシャックなら rest は空で、
    公開した T924 だけがバトルゾーンに出る。"""
    e = _setup_evo(rules, ["T924"])
    st = _drive(e, play="play:T1569",
                stop=lambda e: len(e.bz_tops(0)) == 2)
    assert st["played"]
    assert sorted(_bz_top_defns(e, 0)) == ["T1569", "T924"]
    assert _zone_defns(e, "graveyard", 0) == []


def test_pilot644_no_evo_no_reveal(rules):
    """対照: 進化しなければ何も公開されない。"""
    e = _setup_evo(rules, ["T924", "T003"])
    st = _drive(e, play=None,
                stop=lambda e: e.s.turn >= 2)
    assert not st["played"]
    assert _in_zone(e, "deck", 0, "T924")
    assert _in_zone(e, "deck", 0, "T003")
    assert _in_zone(e, "bz", 0, "T924")
    assert not _in_zone(e, "bz", 0, "T1569")


def test_pilot644_evolution_creature_is_not_hit(rules):
    """対照: 進化クリーチャーは hit にならない。山札の上が
    T1569 自身（進化・名前にボルシャックなし）なら素通りし、
    その下の T924 で止まる。"""
    e = _setup_evo(rules, ["T924", "T1569"])
    st = _drive(e, play="play:T1569",
                stop=lambda e: len(e.bz_tops(0)) == 2)
    assert st["played"]
    assert sorted(_bz_top_defns(e, 0)) == ["T1569", "T924"]
    # T1569（山札の上の進化カード）は rest として墓地へ
    assert _in_zone(e, "graveyard", 0, "T1569")
