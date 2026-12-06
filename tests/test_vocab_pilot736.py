"""第736弾パイロット: all_civs_treatment（進化元としてすべての文明を持つかのように扱う）。

実カード dm25rp4-045 KUMPU-外套膝92（自然コスト2、G-NEO進化）の形:
「自分のクリーチャーがすべての文明を持つかのように、その上に
進化クリーチャーを置いてもよい。」

新語彙なし: 進化元フィルタの文明指定だけを肩代わりする許可 evolve_civ_any
（第304弾）は既存で、先例は自己付与（レオパルド形）。本カードはそれを
自軍全体へ広げる組合せ: static {affects: {zone: bz, owner: you,
filter: {types: [creature]}}, mod: {allow: [evolve_civ_any]}}。
全面付与の add_civs と違い、特性そのものは変えない（原文が進化を置く
場面に限定した読み替えのため）。

T1718 KUMPU型で検証する:
(1) KUMPU型が場にいると、自然のクリーチャー（T001）の上に火文明を
    進化元に要求する進化クリーチャー（T058）を置ける。
(2) KUMPU型がいないと置けない（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_DM25RP4_045 = {
    "id": "dm25rp4-045",
    "name": "KUMPU-外套膝92",
    "types": ["creature"],
    "civs": ["nature"],
    "cost": 2,
    "power": 2000,
    "races": ["スノーフェアリー", "テクノ・サムライ"],
    "mana": 1,
    "neo": True,
    "evolve_from": {"types": ["creature"]},
    "keywords": ["g_neo"],
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"allow": ["evolve_civ_any"]}},
    ],
    "text": "G-NEO進化：クリーチャー１体の上に置いてもよい。（カードが下にあれば、NEO進化クリーチャーとして扱い、離れる時、かわりに下のカードすべてが離れる）自分のクリーチャーがすべての文明を持つかのように、その上に進化クリーチャーを置いてもよい。",
    "source": {"official": "dm25rp4-045", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot736_parse():
    parse_card(copy.deepcopy(FORM_DM25RP4_045), TABLES)
    parse_card(find(PROTO, "T1718"), TABLES)


def test_pilot736_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM25RP4_045)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot736_invalid_forms():
    bad = copy.deepcopy(FORM_DM25RP4_045)
    bad["abilities"][0]["mod"]["allow"] = ["evolve_anywhere"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM25RP4_045)
    bad["abilities"][0]["affects"] = {"zone": "moon", "owner": "you"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _main_options(e):
    for _ in range(40):
        d = e.advance()
        if d is None:
            return []
        if d["kind"] == "main":
            return [o["key"] for o in d["options"]]
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return []


def test_pilot736_evolve_civ_any_covers_base(rules):
    e = setup(rules, {"bz": ["T1718", "T001"], "hand": ["T058"],
                      "mana": ["T005"] * 6}, {})
    assert any(k.startswith("play:T058") for k in _main_options(e))


def test_pilot736_without_kumpu_cannot_evolve(rules):
    e = setup(rules, {"bz": ["T001"], "hand": ["T058"],
                      "mana": ["T005"] * 6}, {})
    assert not any(k.startswith("play:T058") for k in _main_options(e))
