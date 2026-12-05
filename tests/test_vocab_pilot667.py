# -*- coding: utf-8 -*-
"""第667弾: attack_condition — 「このターン、自分の「ブロッカー」を持つ
クリーチャーをバトルゾーンに出した後でしか、相手プレイヤーを攻撃できない」。

形: static deny attack_player + if {cmp: [entered {owner: you, filter:
{keyword: blocker}}, ==, 0]}。entered はこのターンに出したクリーチャーの
履歴（turn_counters）で、filter は問い合わせ時点の特性で絞る（第515弾）。
entered は _simple_expr ではないため _is_plain は偽になり Rust には載らない
（Python フォールバック。deny_if への載せ替えは不要）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1597 = {
    "id": "T1597", "name": "白騎士の精霊アルドラ型",
    "types": ["creature"], "civs": ["light"],
    "cost": 12, "power": 15500, "races": ["エンジェル・コマンド"], "mana": 1,
    "keywords": ["blocker", "triple_breaker"],
    "text": ("ブロッカーこのターン、自分の「ブロッカー」を持つクリーチャーをバトルゾーンに"
             "出した後でしか、このクリーチャーは相手プレイヤーを攻撃できない。T・ブレイカー"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"cmp": [{"entered": {"owner": "you",
                                     "filter": {"keyword": "blocker"}}},
                        "==", 0]},
         "mod": {"deny": ["attack_player"]}},
    ],
    "source": {"official": "pilot667", "review": "synthetic"},
}

GUARDIAN = "T1597"
# ブロッカーの踏み台（光・コスト2。CIP は超化獣が出た時だけなのでここでは発火しない）
BLOCKER = "dm24rp2-053"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, summon_blocker):
    """ターン1に T1597 が攻撃決定を迎える。
    summon_blocker=False: ブロッカーを出さない。攻撃決定に
    attack:T1597:player は無く、attack:T1597:T001 はある。
    summon_blocker=True: main で dm24rp2-053 を召喚してから攻撃決定を迎える。
    attack:T1597:player があり、選ぶとシールドが3枚割れる。
    照合点は相手ターン2開始の charge 決定。
    """
    e = setup(rules,
              {"hand": [BLOCKER] if summon_blocker else [],
               "mana": ["dm24ex4-062", "dm24ex4-084"],
               "bz": [GUARDIAN], "deck": ["T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    # 相手の T001 は setup 直後に直接タップする（自分のターン開始のアンタップは
    # 自分のクリーチャーだけなので、相手のタップはターン1の間残る）。
    # 手札が空だと自分の charge は pass だけになり決定自体が省略され、
    # 攻撃対象が無ければ攻撃フェイズも飛ばされるため、タップを仕込まないと
    # 攻撃決定がそもそも現れない。
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = {"attacked": False, "summoned": False, "saw_attack": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1:
            assert st["saw_attack"], "攻撃決定を観測していない"
            if summon_blocker:
                assert st["summoned"], "ブロッカーを召喚していない"
                assert st["attacked"], "プレイヤー攻撃をしていない"
                assert len(_defns(e, "shield", 1)) == 2, \
                    _defns(e, "shield", 1)
                assert BLOCKER in _defns(e, "bz", 0), _defns(e, "bz", 0)
            else:
                assert not st["attacked"], "ブロッカー無しでプレイヤー攻撃した"
                assert len(_defns(e, "shield", 1)) == 5, \
                    _defns(e, "shield", 1)
            assert GUARDIAN in _defns(e, "bz", 0), _defns(e, "bz", 0)
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if summon_blocker and not st["summoned"] \
                    and f"play:{BLOCKER}" in keys:
                e.answer([keys.index(f"play:{BLOCKER}")])
                st["summoned"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            assert not st["saw_attack"], "攻撃決定が2回出た"
            st["saw_attack"] = True
            if summon_blocker:
                assert f"attack:{GUARDIAN}:player" in keys, keys
                e.answer([keys.index(f"attack:{GUARDIAN}:player")])
                st["attacked"] = True
            else:
                assert f"attack:{GUARDIAN}:player" not in keys, keys
                assert f"attack:{GUARDIAN}:T001" in keys, keys
                e.answer([keys.index("pass")])
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot667_parse():
    assert parse_card(FORM_T1597, TABLES) is not None


def test_pilot667_schema():
    import json

    import jsonschema
    from pathlib import Path
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1597))
    assert errs == [], [e.message for e in errs]


def test_pilot667_invalid():
    bad = dict(FORM_T1597)
    bad["abilities"] = [
        {"kind": "static", "affects": "self",
         "if": {"cmp": [{"entered": {"owner": "you",
                                     "filter": {"keyword": "nonsense"}}},
                        "==", 0]},
         "mod": {"deny": ["attack_player"]}},
    ]
    with pytest.raises(Exception):
        parse_card(bad, TABLES)


def test_pilot667_no_blocker_entered_cannot_attack_player(rules):
    """ブロッカーを出していないターン、プレイヤー攻撃の選択肢は無いが
    クリーチャー攻撃の選択肢はある。"""
    st = _run(rules, summon_blocker=False)
    assert st["saw_attack"] and not st["attacked"] and st["checked"]


def test_pilot667_blocker_entered_can_attack_player(rules):
    """ブロッカーを出したターン、プレイヤー攻撃できてシールドが3枚割れる。"""
    st = _run(rules, summon_blocker=True)
    assert st["saw_attack"] and st["summoned"] and st["attacked"] and st["checked"]
