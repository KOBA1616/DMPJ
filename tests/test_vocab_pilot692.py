# -*- coding: utf-8 -*-
"""第692弾: dmrp04m-036 ドクターDr． —
出た時、そのターン相手の奇数コスト・クリーチャーは攻撃もブロックもできない。

対象: dmrp04m-036（火 / コスト6 / パワー3000、ジョーカーズ。
by_product rp04m.jsonl）。同名別刷りなし。

新語彙: フィルタ `cost_odd: true`（コストが奇数か）。
defs.py の FILTER_KEYS＋bool 検証、selectors.py の filter_match、
rustcore.py の _FILTER_BOOLS、Rust engine.rs の filter_ok、
card.schema.json 再生成（cost_odd の3箇所のみ）。
schema.py は FILTER_KEYS から自動生成のため変更なし。

形: CIP 誘発＋modify（dm25rp3-025 の確立形）。
select は count: all（全対象。count 無しだと既定1枚の選択決定になる）。
mod deny [attack_player, attack_creature, block]、duration end_of_turn。

テスト上の注意:
- マナは火の T1643 を10枚（T001 は自然のため火コストを払えない）。
  10枚とも同一 defn のため pay_mana の組み合わせは1通りで決定は出ず、
  召喚は advance() 内で解決する。
- 手札が T1642 だけだと召喚後に main が再提示されずターンが終わり、
  end_of_turn の deny が1回の advance() の中で消えてしまう。
  手札にもう1枚出せるカード（T1644）を置き、召喚後の main 再提示で
  deny を観測する。
- CIP 誘発の解決は召喚後の advance() で進むため、chars の deny を
  各 advance() 後にポーリングして照合する（ターン終了で消えるため、
  現れた時点で止める）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1642 = {
    "id": "T1642", "name": "ドクターDr．型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 3000, "mana": 1,
    "races": ["ジョーカーズ"],
    "keywords": ["s_trigger"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "cost_odd": True},
                         "count": "all"},
              "mod": {"deny": ["attack_player", "attack_creature",
                               "block"]},
              "duration": "end_of_turn"},
         ]},
    ],
    "text": ("S・トリガー（このクリーチャーをシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ召喚してもよい）\n"
             "このクリーチャーがバトルゾーンに出た時、そのターン、相手のコストが"
             "奇数のクリーチャーは、攻撃もブロックもできない。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, defn, player=1):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def test_pilot692_parse():
    d = find(PROTO, "T1642")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1642
    parse_card(d, TABLES)


def test_pilot692_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1642)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot692_invalid_forms():
    bad = copy.deepcopy(FORM_T1642)
    bad["abilities"][0]["effect"][0]["select"]["filter"]["cost_odd"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1642)
    bad2["abilities"][0]["effect"][0]["select"]["filter"]["cost_even"] = True
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot692_cost_odd_filter(rules):
    """cost_odd フィルタの直接照合: 奇数コストにのみ当たる。"""
    e = setup(rules,
              {"shield": ["T001"] * 5},
              {"bz": ["T1643", "T1644"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    odd = _bz_cid(e, "T1643")
    even = _bz_cid(e, "T1644")
    assert e.filter_match(odd, {"cost_odd": True})
    assert not e.filter_match(odd, {"cost_odd": False})
    assert not e.filter_match(even, {"cost_odd": True})
    assert e.filter_match(even, {"cost_odd": False})


def test_pilot692_cip_denies_odd_cost_only(rules):
    """T1642 を召喚すると CIP で相手の奇数コスト・クリーチャーだけに
    deny [attack_player, attack_creature, block] が付く。偶数は付かない。"""
    e = setup(rules,
              {"hand": ["T1642", "T1644"], "mana": ["T1643"] * 10,
               "shield": ["T001"] * 5},
              {"bz": ["T1643", "T1644"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    odd = _bz_cid(e, "T1643")
    even = _bz_cid(e, "T1644")
    seen = False
    for _ in range(60):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        deny = e.chars_ro(odd).get("deny", [])
        if ("attack_player" in deny and "attack_creature" in deny
                and "block" in deny):
            seen = True
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "play:T1642" in keys:
            e.answer([keys.index("play:T1642")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert seen, "CIP の deny が奇数クリーチャーに付かなかった"
    assert "T1642" in [e.s.cards[c].defn for c in e.zlist("bz", 0)]
    even_deny = e.chars_ro(even).get("deny", [])
    assert "attack_player" not in even_deny
    assert "attack_creature" not in even_deny
    assert "block" not in even_deny
