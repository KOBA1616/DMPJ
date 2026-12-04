"""語彙パイロット第645弾: cost_reduction_per_shared_race
（《闇鍋男》の「このクリーチャーと同じ種族を１つでも持つ自分の
クリーチャー１体につき、このクリーチャーの召喚コストを１少なく
する。ただし、コストは０以下にはならない」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- コスト軽減は static（zone: hand、affects: self）の mod
  {cost: {amount: -1, count: {...}}, cost_min: 1}
  （dm21-020 の cost_reduce_per_element と同型。cost_min: 1
  が「コストは０以下にはならない」）。
- 「同じ種族を１つでも持つ」は count の filter {types:
  [creature], races: [このクリーチャーの種族すべて]}。
  filter_match の races は積集合判定（少なくとも1つ共有すれば
  合致。第645弾で実測確認）なので、種族の部分一致である
  race_has（「ゴッド」が「ゴッド・ノヴァ」にも当たる）では
  なく races を使うこと。races は要素の完全一致なので
  ゴッド・ノヴァは「ゴッド」に当たらない。
- T1570 闇鍋男型: dm22ex2-056 と同形。踏み台: T053
  （ゴッド、能力なし）、T131（ソニック・コマンド、能力なし）、
  T1065（ドラゴン・ゾンビ、能力なし）、T1294
  （デーモン・コマンド、能力なし）、T552（オリジン、能力なし）、
  T424（ソニック・コマンド、能力なし）、dmd12-005 イズモ
  （ゴッド・ノヴァ／オラクル、能力なし。共有しない対照）。
  マナは闇の T053×6。支払いは pay_mana 決定の先頭選択肢の
  cids 数＝実効コストで測る。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1570 = ("このクリーチャーと同じ種族を１つでも持つ自分の"
             "クリーチャー１体につき、このクリーチャーの召喚コスト"
             "を１少なくする。ただし、コストは０以下にはならない。\n"
             "W・ブレイカー（このクリーチャーはシールドを２つ"
             "ブレイクする）")

SHARED_RACES = ["デーモン・コマンド", "ソニック・コマンド",
                "ドラゴン・ゾンビ", "ゴッド", "オリジン", "ヘドリアン"]

FORM_1570 = {
    "id": "T1570", "name": "T1570 闇鍋男型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 6000, "races": list(SHARED_RACES),
    "mana": 1, "text": TEXT_1570,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"],
                                               "races": list(SHARED_RACES)}}},
                 "cost_min": 1}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot645_parse_and_skeleton():
    d = find(PROTO, "T1570")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1570
    parse_card(d, TABLES)


def test_pilot645_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1570)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot645_invalid_forms():
    bad = {**FORM_1570,
           "abilities": [{**FORM_1570["abilities"][0],
                          "mod": {"cost": {"amount": -1,
                                           "count": {"zone": "bogus"}}}}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, play=None, stop=None, limit=600):
    """charge は pass。play が指定されればターン1の main で
    そのカードを出す。pay_mana の先頭選択肢の cids 数を記録
    する（＝実効コスト）。"""
    state = {"played": False, "paid": None}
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
            state["paid"] = len(d["options"][0].get("cids") or [])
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


def _setup_cost(rules, own_bz):
    # マナは闇7種（異なる defn）。支払いの組み合わせが複数に
    # なるため pay_mana 決定が出る（同一 defn 6枚だけだと
    # 組み合わせが1通りで決定が出ない）。
    return setup(rules,
                 {"hand": ["T1570"],
                  "mana": ["T053", "T131", "T1065", "T1294",
                           "T424", "T1076", "T1122"],
                  "bz": list(own_bz), "shield": ["T001"] * 5},
                 {"shield": ["T001"] * 5},
                 filler="T001")


def test_pilot645_no_shared_race_cost_six(rules):
    """対照: 共有種族がなければコスト6（マナ6枚をタップ）。"""
    e = _setup_cost(rules, [])
    st = _drive(e, play="play:T1570",
                stop=lambda e: _in_zone(e, "bz", 0, "T1570"))
    assert st["played"]
    assert st["paid"] == 6
    assert _in_zone(e, "bz", 0, "T1570")


def test_pilot645_two_shared_races_cost_four(rules):
    """共有種族2体（ゴッド＋ソニック・コマンド）でコスト4。"""
    e = _setup_cost(rules, ["T053", "T131"])
    st = _drive(e, play="play:T1570",
                stop=lambda e: _in_zone(e, "bz", 0, "T1570"))
    assert st["played"]
    assert st["paid"] == 4
    assert _in_zone(e, "bz", 0, "T1570")


def test_pilot645_multi_race_creature_counts_once(rules):
    """対照: 複数種族を共有する1体は1体分だけ数える。
    dmx12b-009 究極男（オリジン／ヘドリアン）は共有2種族だが
    1体分でコスト5。"""
    e = _setup_cost(rules, ["dmx12b-009"])
    st = _drive(e, play="play:T1570",
                stop=lambda e: _in_zone(e, "bz", 0, "T1570"))
    assert st["played"]
    assert st["paid"] == 5


def test_pilot645_god_nova_does_not_count(rules):
    """対照: ゴッド・ノヴァ（イズモ）は「ゴッド」を共有しない
    ので数えない。race_has の部分一致では誤って数えてしまう
    ため、races（要素の完全一致）を使う根拠。"""
    e = _setup_cost(rules, ["dmd12-005"])
    st = _drive(e, play="play:T1570",
                stop=lambda e: _in_zone(e, "bz", 0, "T1570"))
    assert st["played"]
    assert st["paid"] == 6


def test_pilot645_cost_floor_is_one(rules):
    """共有種族6体でもコストは1までしか下がらない
    （cost_min: 1）。"""
    e = _setup_cost(rules, ["T053", "T131", "T1065",
                            "T1294", "T552", "T424"])
    st = _drive(e, play="play:T1570",
                stop=lambda e: _in_zone(e, "bz", 0, "T1570"))
    assert st["played"]
    assert st["paid"] == 1
    assert _in_zone(e, "bz", 0, "T1570")


def test_pilot645_no_summon_without_mana(rules):
    """対照: マナがなければ召喚できない（main に選択肢が出ない）。"""
    e = setup(rules,
              {"hand": ["T1570"], "mana": [],
               "bz": ["T053"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, play="play:T1570",
                stop=lambda e: e.s.turn >= 2)
    assert not st["played"]
    assert st["paid"] is None
    assert not _in_zone(e, "bz", 0, "T1570")
