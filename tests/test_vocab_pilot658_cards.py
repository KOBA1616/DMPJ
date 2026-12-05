"""第658弾 cards_under_this_creature の実カードテスト。
dm23-003《九龍騎神ドラン・ギレオス》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot658.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1586 型と同形で、実カードで次を確認する。
- CIP: ティラノ・ドレイクの上に置いた場合のみ相手の手札を1枚捨てさせる
- 攻撃時: 下にドラゴンがあれば相手のアンタップ・クリーチャーを1体破壊する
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

CARD = "dm23-003"

FORM_003 = {
    "id": CARD, "name": "九龍騎神ドラン・ギレオス",
    "types": ["creature", "evolution"], "civs": ["darkness"],
    "cost": 7, "power": 7000,
    "races": ["ドラゴン・ゾンビ", "ティラノ・ドレイク"], "mana": 1,
    "text": ("進化-自分のドラゴン・ゾンビまたはティラノ・ドレイク１体の上に置く。\n"
             "このクリーチャーをバトルゾーンに出した時、ティラノ・ドレイクの上に置いた場合、"
             "相手の手札を見てその中から１枚選び、捨てさせる。\n"
             "このクリーチャーが攻撃する時、このクリーチャーの下にあるカードをすべて見せてもよい。"
             "その中にドラゴンがあれば、相手のアンタップされているクリーチャーを１体破壊する。\n"
             "W・ブレイカー"),
    "evolve_from": {"races": ["ドラゴン・ゾンビ", "ティラノ・ドレイク"]},
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "evolve_base",
                  "subject": {"filter": {"races": ["ティラノ・ドレイク"]}},
                  "top": "self"},
         "effect": [
             {"op": "discard",
              "select": {"zone": "hand", "owner": "opp", "look": True, "count": 1}},
         ]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "if",
                   "cond": {"exists": {"under_of": {"ref": "self"},
                                       "filter": {"races": ["ドラゴン"]}}},
                   "then": [
                       {"op": "destroy",
                        "select": {"zone": "bz", "owner": "opp",
                                   "filter": {"tapped": False, "types": ["creature"]},
                                   "count": 1}},
                   ]},
              ]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot658_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_003
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, base, mid=False, attack=False):
    """dm23-003 を進化で出す（mid なら T532→T1587→dm23-003 をターン1に重ねる）。
    attack ならターン3に dm23-003 でプレイヤーへ攻撃する。相手ターン2の最初の
    決定時点（turn==4）で墓地・手札・バトルゾーン・シールドを照合する。"""
    e = setup(rules,
              {"bz": ["T532"] if mid else [base],
               "hand": [CARD] + (["T1587"] if mid else []),
               "mana": ["T1065"] * 9,
               "shield": ["T001"] * 5},
              {"hand": ["T619"], "bz": ["T001"] if attack else [],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = {"t1587": False, "card": False, "attacked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4:
            assert CARD in _defns(e, "bz", 0), _defns(e, "bz", 0)
            top = next(e.s.cards[c] for c in e.bz_tops(0) if e.s.cards[c].defn == CARD)
            assert [e.s.cards[c].defn for c in top.under] == (["T1587", "T532"] if mid else [base]), \
                [e.s.cards[c].defn for c in top.under]
            if attack:
                if mid:
                    assert "T001" not in _defns(e, "bz", 1), _defns(e, "bz", 1)
                    assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                else:
                    assert "T001" in _defns(e, "bz", 1), _defns(e, "bz", 1)
                    assert "T001" not in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                assert len(_defns(e, "shield", 1)) == 3, \
                    f"相手シールドが 5-2=3 になっていない: {len(_defns(e, 'shield', 1))}"
            if base == "T615" or mid:
                assert "T619" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
            else:
                assert "T619" not in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                assert "T619" in _defns(e, "hand", 1), _defns(e, "hand", 1)
            return
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if mid and not played["t1587"] and "play:T1587" in keys:
                e.answer([keys.index("play:T1587")])
                played["t1587"] = True
            elif not played["card"] and f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
                played["card"] = True
            elif "pass" in keys:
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
        elif kind == "choose_cards":
            hit = [i for i, k in enumerate(keys) if "T532" in k or "T1587" in k or "T615" in k or "T1065" in k]
            e.answer(hit[:1] if hit else list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if attack and e.s.turn == 3 and not played["attacked"] and f"attack:{CARD}:player" in keys:
                e.answer([keys.index(f"attack:{CARD}:player")])
                played["attacked"] = True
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
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("ターン4の照合に到達しなかった")


def test_pilot658_cards_cip_fires_on_tyrano_drake_base(rules):
    """CIP: ティラノ・ドレイクの上に置いた場合、相手の手札を1枚捨てさせる。"""
    _run(rules, base="T615")


def test_pilot658_cards_cip_silent_on_dragon_zombie_base(rules):
    """CIP: ドラゴン・ゾンビの上に置いた場合、捨てさせない。"""
    _run(rules, base="T1065")


def test_pilot658_cards_attack_destroys_when_dragon_under(rules):
    """攻撃時: 下にドラゴンがあれば、相手のアンタップ・クリーチャーを破壊する。"""
    _run(rules, base="T615", mid=True, attack=True)


def test_pilot658_cards_attack_silent_when_no_dragon_under(rules):
    """攻撃時: 下にドラゴンが無ければ、相手クリーチャーを破壊しない。"""
    _run(rules, base="T615", attack=True)
