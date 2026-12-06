"""第735弾パイロット: all_civs_treatment（自分のカードをすべての文明として扱う）。

実カード dmex16-031 覇王類虹色目 イメン＝ボアロ（自然コスト7）の形:
「バトルゾーンと山札にある自分のカードを、すべての文明のカードとして扱う」
＋「出た時または攻撃する時、コスト5以下のクリーチャーを1体、自分の
マナゾーンから出してもよい」。

新語彙なし: 「すべての文明として扱う」は第123弾の確立形
mod: {add_civs: [light, water, darkness, fire, nature]} で、ゾーンごとに
常在型を分ける（dm24ex3-tf32 の分割形）。マナゾーンから出す部分は
may ＋ move {zone: mana, to: bz, reason: put} の定型。

T1717 イメン型で検証する:
(1) 場と山札の自分のカードの特性文明が全5文明になる（イメン型が無い対照つき）。
(2) 出た時にマナゾーンのコスト5以下のクリーチャーを場に出せる。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ALL_CIVS = ["light", "water", "darkness", "fire", "nature"]

FORM_DMEX16_031 = {
    "id": "dmex16-031",
    "name": "覇王類虹色目 イメン＝ボアロ",
    "types": ["creature"],
    "civs": ["nature"],
    "cost": 7,
    "power": 7000,
    "races": ["ビーストフォーク號", "ジュラシック・コマンド・ドラゴン"],
    "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "move",
              "select": {"zone": "mana", "owner": "you",
                         "filter": {"types": ["creature"], "cost_le": 5},
                         "count": 1},
              "to": "bz", "reason": "put"}]}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "move",
              "select": {"zone": "mana", "owner": "you",
                         "filter": {"types": ["creature"], "cost_le": 5},
                         "count": 1},
              "to": "bz", "reason": "put"}]}]},
        {"kind": "static", "affects": {"zone": "bz", "owner": "you"},
         "mod": {"add_civs": ALL_CIVS}},
        {"kind": "static", "affects": {"zone": "deck", "owner": "you"},
         "mod": {"add_civs": ALL_CIVS}},
    ],
    "text": "W・ブレイカー。このクリーチャーが出た時または攻撃する時、コスト５以下のクリーチャーを１体、自分のマナゾーンから出してもよい。バトルゾーンと山札にある自分のカードを、すべての文明のカードとして扱う。",
    "source": {"official": "dmex16-031", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot735_parse():
    parse_card(copy.deepcopy(FORM_DMEX16_031), TABLES)
    parse_card(find(PROTO, "T1717"), TABLES)


def test_pilot735_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMEX16_031)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot735_invalid_forms():
    bad = copy.deepcopy(FORM_DMEX16_031)
    bad["abilities"][2]["mod"]["add_civs"] = ["purple"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMEX16_031)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["filter"]["cost_le"] = "5"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _cid(e, defn, p=0):
    return next(i for i, c in enumerate(e.s.cards)
                if c.defn == defn and c.controller == p)


def test_pilot735_all_civs_on_bz_and_deck(rules):
    e = setup(rules, {"bz": ["T1717", "T001"], "deck": ["T004"]}, {})
    assert set(e.chars(_cid(e, "T001"))["civs"]) == set(ALL_CIVS)
    assert set(e.chars(_cid(e, "T004"))["civs"]) == set(ALL_CIVS)
    e2 = setup(rules, {"bz": ["T001"], "deck": ["T004"]}, {})
    assert e2.chars(_cid(e2, "T001"))["civs"] == ["nature"]
    assert e2.chars(_cid(e2, "T004"))["civs"] == ["light"]


def test_pilot735_cip_put_from_mana(rules):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1717"],
               "mana": ["T001"] * 6 + ["T004"],
               "shield": ["T001"], "deck": ["T001"] * 10},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    played = False
    for _ in range(200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T1717" in keys and not played:
            e.answer([keys.index("play:T1717")])
            played = True
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o["key"].startswith("mana:T004")]
            e.answer(idx[:1] if idx else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if played and e.s.cards[_cid(e, "T004")].zone == "bz":
            break
    assert played
    assert e.s.cards[_cid(e, "T004")].zone == "bz"
