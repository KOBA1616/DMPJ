"""第740弾パイロット: knight_magic の pattern フィルタ拡張（トレボール）。

実カード dmex17-083 魔光ドラム・トレボール／魔弾バレット・バイス
（ツインパクト）のクリーチャー面:
「自分の『ナイト・マジック』を持つ呪文を唱えるコストを1少なくしてもよい。
ただし、コストは0以下にはならない」
を表すフィルタが無く rejects に残っていた。ナイト・マジック自体は
第738弾の if＋may 再実行イディオムとして呪文本体に書かれるため、
「ナイト・マジックを持つ呪文」は pattern フィルタで定義判定する
（第528弾の pattern 機構に knight_magic を追加: defs.PATTERN_FILTERS と
selectors._pattern_of、Rust 側 engine.rs の pattern 判定も同形）。

クリーチャー面の形:
  static {affects: {zone: hand, owner: you,
                    filter: {types: [spell], pattern: knight_magic}},
          mod: {cost: -1, cost_min: 1}}
cost_min は pay_cost の集約で下限として効く（core.py）。呪文面は partial の
変換済み（discard＋イディオム）をそのまま使う。

T1722 トレボール型／バレット・バイス型で検証する:
(1) トレボール型が場にいると、手札のナイト・マジック呪文（T1721 呪文面、
    コスト2）の支払いが1になる。
(2) トレボール型がいないと支払いは2のまま（対照）。
(3) トレボール型が2体いても支払いは1で止まる（下限 cost_min: 1）。
(4) ナイト・マジックを持たない通常呪文（T056、コスト3）は軽減されない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_DISCARD = {"op": "discard",
            "select": {"zone": "hand", "owner": "opp", "chooser": "opp", "count": 1}}
_SPELL_FACE_BODY = [
    _DISCARD,
    {"op": "if",
     "cond": {"exists": {"zone": "bz", "owner": "you",
                         "filter": {"race_has": "ナイト"}}},
     "then": [{"op": "may", "body": [copy.deepcopy(_DISCARD)]}]},
]

FORM_DMEX17_083 = {
    "id": "dmex17-083",
    "name": "魔光ドラム・トレボール / 魔弾バレット・バイス",
    "faces": [
        {"name": "魔光ドラム・トレボール",
         "types": ["creature"], "civs": ["darkness"], "cost": 2, "power": 1000,
         "races": ["ガーゴイル", "ナイト"],
         "abilities": [
             {"kind": "static",
              "affects": {"zone": "hand", "owner": "you",
                          "filter": {"types": ["spell"], "pattern": "knight_magic"}},
              "mod": {"cost": -1, "cost_min": 1}},
         ]},
        {"name": "魔弾バレット・バイス",
         "types": ["spell"], "civs": ["darkness"], "cost": 4,
         "races": ["ナイト"],
         "spell": _SPELL_FACE_BODY},
    ],
    "mana": 1,
    "text": "魔光ドラム・トレボール: 自分の「ナイト・マジック」を持つ呪文を唱えるコストを１少なくしてもよい。ただし、コストは０以下にはならない。／魔弾バレット・バイス: 相手は自身の手札を１枚選び、捨てる。ナイト・マジック（バトルゾーンに自分のナイトがあれば、この呪文の能力をもう一度使ってもよい）",
    "source": {"official": "dmex17-083", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot740_parse():
    parse_card(copy.deepcopy(FORM_DMEX17_083), TABLES)
    parse_card(find(PROTO, "T1722"), TABLES)


def test_pilot740_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMEX17_083)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot740_invalid_forms():
    bad = copy.deepcopy(FORM_DMEX17_083)
    bad["faces"][0]["abilities"][0]["affects"]["filter"]["pattern"] = "bogus_magic"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMEX17_083)
    bad["faces"][0]["abilities"][0]["mod"]["cost_min"] = "1"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _tapped_mana(e, p=0):
    return sum(1 for c in e.s.zones["mana"][p] if e.s.cards[c].tapped)


def _cast(e, key):
    """key（play:<defn>:<face>）の呪文を唱え、解決して墓地に落ちるまで進める。"""
    s = e.s
    for _ in range(200):
        if any(e.s.cards[c].defn == key.split(":")[1]
               for c in s.zones["graveyard"][0]):
            return
        d = e.advance()
        if d is None or s.result is not None or s.active == 1:
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and key in keys:
            e.answer([keys.index(key)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))


def _setup(rules, hand, bz):
    return scenario.build(rules, {
        "p0": {"hand": hand, "mana": ["T008"] * 5, "bz": bz,
               "graveyard": ["T001", "T004"],
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"hand": ["T001", "T004"],
               "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot740_cost_reduced_with_trebor(rules):
    e = _setup(rules, ["T1721"], ["T1722"])
    _cast(e, "play:T1721:1")
    assert _tapped_mana(e) == 1   # コスト2 → 1


def test_pilot740_cost_full_without_trebor(rules):
    e = _setup(rules, ["T1721"], [])
    _cast(e, "play:T1721:1")
    assert _tapped_mana(e) == 2   # 対照: 軽減なし


def test_pilot740_cost_floor_with_two_trebors(rules):
    e = _setup(rules, ["T1721"], ["T1722", "T1722"])
    _cast(e, "play:T1721:1")
    assert _tapped_mana(e) == 1   # 2-2=0 にはならず下限1で止まる


def test_pilot740_plain_spell_not_reduced(rules):
    e = _setup(rules, ["T056"], ["T1722"])
    _cast(e, "play:T056")
    assert _tapped_mana(e) == 3   # ナイト・マジックを持たない呪文は不変
