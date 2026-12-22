# -*- coding: utf-8 -*-
"""第663弾の実カードテスト: dm06-021《キュロロ》（choose_own_shields_to_be_broken）。

実カードでプロト T1593 と同じ挙動（ブレイクされるシールドを被害者が選ぶ）に
なることを確かめる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_017 = {
    "id": "dm06-021", "name": "キュロロ",
    "types": ["creature"], "civs": ["water"],
    "cost": 6, "power": 2000, "races": ["サイバーロード"], "mana": 1,
    "text": ("このクリーチャーがバトルゾーンにある間、自分のシールドが相手のクリーチャーに"
             "ブレイクされるとき、ブレイクされるシールドを裏向きのまま自分で選ぶ。"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"break_chooser": "victim"}},
    ],
}

GUARDIAN = "dm06-021"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, with_kyuroro):
    e = setup(rules,
              {"bz": [GUARDIAN] if with_kyuroro else ["T001"],
               "mana": ["T012"] * 6,
               "shield": ["T960", "T001", "T001", "T001", "T001"]},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    t960 = next(c for c in e.zlist("shield", 0) if e.s.cards[c].defn == "T960")
    st = {"attacked": False, "chooser": None, "chose_t960": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 1:
            if not st["attacked"] and "attack:T001:player" in keys:
                e.answer([keys.index("attack:T001:player")])
                st["attacked"] = True
            elif st["attacked"] and not st["checked"]:
                if with_kyuroro:
                    assert st["chooser"] == 0, f"選択者が被害者でない: {st['chooser']}"
                    assert st["chose_t960"], "T960 のシールドを選べていない"
                    assert "T960" in _defns(e, "hand", 0), _defns(e, "hand", 0)
                    assert len(_defns(e, "shield", 0)) == 4, _defns(e, "shield", 0)
                else:
                    assert st["chooser"] == 1, f"選択者が攻撃者でない: {st['chooser']}"
                st["checked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            st["chooser"] = d["player"]
            assert all(o.get("name") == "?" for o in d["options"]), d["options"]
            if with_kyuroro:
                hit = [i for i, o in enumerate(d["options"]) if o.get("cid") == t960]
                assert hit, "T960 のシールドが選択肢に無い"
                e.answer([hit[0]])
                st["chose_t960"] = True
            else:
                e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot663_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dm06-021")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_017
    parse_card(d, TABLES)


def test_pilot663_cards_victim_chooses_own_shield(rules):
    st = _run(rules, with_kyuroro=True)
    assert st["attacked"] and st["chooser"] == 0 and st["chose_t960"]


def test_pilot663_cards_attacker_chooses_without_kyuroro(rules):
    st = _run(rules, with_kyuroro=False)
    assert st["attacked"] and st["chooser"] == 1 and not st["chose_t960"]
