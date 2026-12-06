"""第737弾パイロット: all_civs_treatment（スペース・チャージでこのターン全文明として扱う）。

実カード dmr04-017 極みの香！イタダキマツタケ（光/火/自然コスト4）の形:
「スペース・チャージ：多色。このターン、マナゾーンとバトルゾーンにある
自分のカードを、すべての文明のカードとして扱う。」

新語彙なし: スペース・チャージは第10弾の型（move to mana の誘発、
subject の filter で置かれたカードを絞る）の多色版で、dmr04-019 が同弾の
登録先例。「このターン〜として扱う」は op: modify {select: {zone: [mana, bz],
owner: you, count: all}, mod: {add_civs: [全5文明]}, duration: end_of_turn}。

T1719 イタダキ型で検証する:
(1) 多色カード（T030）をマナに置く → 誘発を使い、場の T001 とマナの
    T004 の特性文明がそのターン全5文明になる。
(2) 単色カードを置く → 誘発せず文明は元のまま（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ALL_CIVS = ["light", "water", "darkness", "fire", "nature"]

FORM_DMR04_017 = {
    "id": "dmr04-017",
    "name": "極みの香！イタダキマツタケ",
    "types": ["creature"],
    "civs": ["light", "fire", "nature"],
    "cost": 4,
    "power": 4000,
    "races": ["ワイルド・ベジーズ", "エイリアン"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "mana",
                  "subject": {"owner": "you", "filter": {"multicolor": True}}},
         "effect": [{"op": "may", "body": [
             {"op": "modify",
              "select": {"zone": ["mana", "bz"], "owner": "you", "count": "all"},
              "mod": {"add_civs": ALL_CIVS},
              "duration": "end_of_turn"}]}]},
    ],
    "text": "マナゾーンに置く時、このカードはタップして置く。スペース・チャージ：多色（自分のマナゾーンに多色カードが置かれた時、このクリーチャーの能力を使ってもよい）。このターン、マナゾーンとバトルゾーンにある自分のカードを、すべての文明のカードとして扱う。",
    "source": {"official": "dmr04-017", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot737_parse():
    parse_card(copy.deepcopy(FORM_DMR04_017), TABLES)
    parse_card(find(PROTO, "T1719"), TABLES)


def test_pilot737_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMR04_017)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot737_invalid_forms():
    bad = copy.deepcopy(FORM_DMR04_017)
    bad["abilities"][0]["effect"][0]["body"][0]["mod"]["add_civs"] = ["purple"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMR04_017)
    bad["abilities"][0]["effect"][0]["body"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _cid(e, defn, p=0, zone=None):
    return next(i for i, c in enumerate(e.s.cards)
                if c.defn == defn and c.controller == p
                and (zone is None or c.zone == zone))


def _charge_and_resolve(e, charge_defn):
    charged = False
    for _ in range(120):
        d = e.advance()
        if d is None or e.s.result is not None:
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and f"charge:{charge_defn}" in keys:
            e.answer([keys.index(f"charge:{charge_defn}")])
            charged = True
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
            e.advance()  # may の本体（modify）が解決した時点の決定を覗く（答えない）
            return  # modify はこのターンの終わりまで。解決直後に止める
        elif charged and kind in ("main", "attack"):
            return  # 誘発が無かった（対照側）: そのターンのうちに止める
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))


def test_pilot737_multicolor_charge_grants_all_civs(rules):
    e = setup(rules, {"bz": ["T1719", "T001"], "hand": ["T030"],
                      "mana": ["T004"]}, {})
    _charge_and_resolve(e, "T030")
    assert set(e.chars(_cid(e, "T001", zone="bz"))["civs"]) == set(ALL_CIVS)
    assert set(e.chars(_cid(e, "T004", zone="mana"))["civs"]) == set(ALL_CIVS)


def test_pilot737_monocolor_charge_no_trigger(rules):
    e = setup(rules, {"bz": ["T1719", "T001"], "hand": ["T001"],
                      "mana": ["T004"]}, {})
    _charge_and_resolve(e, "T001")
    assert e.chars(_cid(e, "T001", zone="bz"))["civs"] == ["nature"]
    assert e.chars(_cid(e, "T004", zone="mana"))["civs"] == ["light"]
