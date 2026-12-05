# -*- coding: utf-8 -*-
"""第693弾: dmx21-021 ゴッド・オブ・ゼット —
名前に《龍神ヘヴィ》《龍神メタル》または《破壊神デス》を持つ
クリーチャーを２体まで、自分の手札からバトルゾーンに出す。

対象: dmx21-021（闇 / コスト8、呪文。by_product x21.jsonl）。
同名別刷りなし。3神はいずれも公式に存在する（by_product）。

新語彙なし。名前リストは filter の any_of＋name（第617弾の
or_filter の確立形）。choose（count 2＋up_to）＋move
{ref: chosen, count: all} で手札から bz へ reason: put。

テスト上の注意:
- マナは闇の T1646 を8枚（T001 は自然のため闇コストを払えない）。
  8枚とも同一 defn のため pay_mana の組み合わせは1通りで決定は出ず、
  唱えは advance() 内で解決する。
- choose の決定は kind choose_cards。選択肢 key は hand:<defn>:<n> 形。
- 唱えた呪文は解決後に墓地へ行く。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

NAME_FILTER = {"types": ["creature"],
               "any_of": [{"name": "龍神ヘヴィ"},
                          {"name": "龍神メタル"},
                          {"name": "破壊神デス"}]}

FORM_T1645 = {
    "id": "T1645", "name": "ゴッド・オブ・ゼット型",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 8, "mana": 1,
    "spell": [
        {"op": "choose",
         "select": {"zone": "hand", "owner": "you",
                    "filter": copy.deepcopy(NAME_FILTER),
                    "count": 2, "up_to": True},
         "as": "chosen"},
        {"op": "move",
         "select": {"ref": "chosen", "count": "all"},
         "to": "bz", "reason": "put"},
    ],
    "text": ("名前に《龍神ヘヴィ》《龍神メタル》または《破壊神デス》を持つ"
             "クリーチャーを２体まで、自分の手札からバトルゾーンに出す。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive_cast(e, pick_defns, limit=60):
    """T1645 を唱え、choose_cards で pick_defns を選ぶ。選んだものが
    bz に出たら True を返す。"""
    picked = False
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if all(x in _defns(e, "bz", 0) for x in pick_defns):
            return True
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:T1645" in keys:
            e.answer([keys.index("play:T1645")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "choose_cards" and not picked:
            idx = [i for i, k in enumerate(keys)
                   if any(k.startswith(f"hand:{x}:") for x in pick_defns)]
            assert idx, f"選べる対象が無い: {keys}"
            e.answer(idx)
            picked = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return False


def test_pilot693_parse():
    d = find(PROTO, "T1645")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1645
    parse_card(d, TABLES)


def test_pilot693_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1645)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot693_invalid_forms():
    bad = copy.deepcopy(FORM_T1645)
    bad["spell"][0]["select"]["filter"]["any_of"] = []
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1645)
    bad2["spell"][1]["reason"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot693_cast_puts_two_named(rules):
    """3神のうち2体を選ぶと、その2体が bz に出て、残りの1体と
    名前リストに無い T1649 は手札に残る。呪文は墓地へ。"""
    e = setup(rules,
              {"hand": ["T1645", "T1646", "T1647", "T1648", "T1649"],
               "mana": ["T1646"] * 8, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert _drive_cast(e, ["T1646", "T1647"])
    assert "T1648" in _defns(e, "hand", 0)
    assert "T1649" in _defns(e, "hand", 0)
    assert "T1645" in _defns(e, "graveyard", 0)


def test_pilot693_cast_with_one_match(rules):
    """対象が1体だけでも up_to で唱えられ、その1体が出る。"""
    e = setup(rules,
              {"hand": ["T1645", "T1646", "T1649"],
               "mana": ["T1646"] * 8, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert _drive_cast(e, ["T1646"])
    assert "T1649" in _defns(e, "hand", 0)
    assert "T1645" in _defns(e, "graveyard", 0)
