"""第645弾 cost_reduction_per_shared_race の実カードテスト。
dm22ex2-056《闇鍋男》の登録形照合と実挙動。プロトテスト
（tests/test_vocab_pilot645.py）とは別 invocation で実行する
こと。登録形は提出形と一致（source に aliases は無い）。

実挙動は T1570 型と同形で、実カードで次を確認する。
- 共有種族がなければコスト6、共有種族2体でコスト4
- 複数種族を共有する1体は1体分だけ数える
- ゴッド・ノヴァは「ゴッド」を共有しないので数えない
- コストは1までしか下がらない
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm22ex2-056"

TEXT_CARD = ("このクリーチャーと同じ種族を１つでも持つ自分の"
             "クリーチャー１体につき、このクリーチャーの召喚コスト"
             "を１少なくする。ただし、コストは０以下にはならない。\n"
             "W・ブレイカー（このクリーチャーはシールドを２つ"
             "ブレイクする）")

SHARED_RACES = ["デーモン・コマンド", "ソニック・コマンド",
                "ドラゴン・ゾンビ", "ゴッド", "オリジン", "ヘドリアン"]

FORM_CARD = {
    "id": CARD, "name": "闇鍋男",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 6000, "races": list(SHARED_RACES),
    "mana": 1, "text": TEXT_CARD,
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


def test_pilot645_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert "aliases" not in d["source"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, play=None, stop=None, limit=600):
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
    return setup(rules,
                 {"hand": [CARD],
                  "mana": ["T053", "T131", "T1065", "T1294",
                           "T424", "T1076", "T1122"],
                  "bz": list(own_bz), "shield": ["T001"] * 5},
                 {"shield": ["T001"] * 5},
                 filler="T001")


def test_pilot645_cards_no_shared_race_cost_six(rules):
    """実カード: 共有種族がなければコスト6。"""
    e = _setup_cost(rules, [])
    st = _drive(e, play=f"play:{CARD}",
                stop=lambda e: _in_zone(e, "bz", 0, CARD))
    assert st["played"]
    assert st["paid"] == 6
    assert _in_zone(e, "bz", 0, CARD)


def test_pilot645_cards_two_shared_races_cost_four(rules):
    """実カード: 共有種族2体でコスト4。"""
    e = _setup_cost(rules, ["T053", "T131"])
    st = _drive(e, play=f"play:{CARD}",
                stop=lambda e: _in_zone(e, "bz", 0, CARD))
    assert st["played"]
    assert st["paid"] == 4
    assert _in_zone(e, "bz", 0, CARD)


def test_pilot645_cards_multi_race_counts_once(rules):
    """実カード: 複数種族を共有する1体は1体分だけ数える
    （究極男はオリジン／ヘドリアンの2種族共有でコスト5）。"""
    e = _setup_cost(rules, ["dmx12b-009"])
    st = _drive(e, play=f"play:{CARD}",
                stop=lambda e: _in_zone(e, "bz", 0, CARD))
    assert st["played"]
    assert st["paid"] == 5


def test_pilot645_cards_god_nova_does_not_count(rules):
    """実カード: ゴッド・ノヴァ（イズモ）は数えない。"""
    e = _setup_cost(rules, ["dmd12-005"])
    st = _drive(e, play=f"play:{CARD}",
                stop=lambda e: _in_zone(e, "bz", 0, CARD))
    assert st["played"]
    assert st["paid"] == 6


def test_pilot645_cards_cost_floor_is_one(rules):
    """実カード: 共有種族6体でもコストは1までしか下がらない。"""
    e = _setup_cost(rules, ["T053", "T131", "T1065",
                            "T1294", "T552", "T424"])
    st = _drive(e, play=f"play:{CARD}",
                stop=lambda e: _in_zone(e, "bz", 0, CARD))
    assert st["played"]
    assert st["paid"] == 1
    assert _in_zone(e, "bz", 0, CARD)
