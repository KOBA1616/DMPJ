"""第634弾 cost_may_per_count の実カードテスト。
dmex17-031《魔光帝フェルナンドVII世 / 魔弾デュアル・ザンジバル》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot634.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1559 型と同形で、実カードで次を確認する。
- 墓地の呪文2枚で pay_cost 11→9、9マナで召喚
- 攻撃誘発で相手 T001 がパワー0→SBA 破壊で墓地へ
- 呪文面（play:dmex17-031:1）で -2000、ナイトがいる時の may でもう一度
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

CARD = "dmex17-031"

TEXT_031 = ("フェルナンドVII世: このクリーチャーの召喚コストを、自分の墓地にある呪文１枚につき１少なくしてもよい。ただし、コストは０以下にはならない。"
            "このクリーチャーが攻撃する時、相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーのパワーは、自分の墓地にある呪文１枚につき －1000される。W・ブレイカー "
            "/ デュアル・ザンジバル: 相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーのパワーを－2000する。"
            "ナイト・マジック（バトルゾーンに自分のナイトがあれば、この呪文の能力をもう一度使ってもよい）")

FORM_031 = {
    "id": CARD,
    "faces": [
        {"name": "魔光帝フェルナンドVII世", "types": ["creature"],
         "civs": ["darkness"], "cost": 11, "power": 11000,
         "races": ["デーモン・コマンド", "ナイト"],
         "abilities": [
             {"kind": "static", "affects": "self", "zone": "hand",
              "mod": {"cost": {"amount": -1,
                               "count": {"zone": "graveyard", "owner": "you",
                                         "filter": {"types": ["spell"]}}},
                      "cost_min": 1}},
             {"kind": "trigger",
              "when": {"event": "attack", "subject": "self"},
              "effect": [
                  {"op": "modify",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"]}, "count": 1},
                   "mod": {"power": {"amount": -1000,
                                     "count": {"zone": "graveyard", "owner": "opp",
                                               "filter": {"types": ["spell"]}}}},
                   "duration": "end_of_turn"}]},
         ],
         "keywords": ["double_breaker"]},
        {"name": "魔弾デュアル・ザンジバル", "types": ["spell"],
         "civs": ["darkness"], "cost": 4, "races": ["ナイト"],
         "spell": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1},
              "mod": {"power": -2000}, "duration": "end_of_turn"},
             {"op": "if",
              "cond": {"exists": {"zone": "bz", "owner": "you",
                                  "filter": {"race_has": "ナイト"}}},
              "then": [
                  {"op": "may",
                   "body": [
                       {"op": "modify",
                        "select": {"zone": "bz", "owner": "opp",
                                   "filter": {"types": ["creature"]}, "count": 1},
                        "mod": {"power": -2000}, "duration": "end_of_turn"}]}]},
         ]},
    ],
    "mana": 1,
    "text": TEXT_031,
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot634_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_031
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _tapped_mana(e, player=0):
    return [c for c in e.zlist("mana", player) if e.s.cards[c].tapped]


def test_pilot634_cards_summon_with_two_spells(rules):
    """実カードで墓地の呪文2枚→ pay_cost 9、9マナで召喚。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T008"] * 9,
               "graveyard": ["T003", "T003"],
               "shield": ["T001"] * 5, "deck": ["T001"] * 10},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == CARD)
    # ツインパクトは手札では face -1。クリーチャー面の pay_cost は face=0 で読む
    assert e.chars_ro(cid, 0)["pay_cost"] == 9
    assert e.chars_ro(cid, 0)["cost"] == 11
    played = False
    for _ in range(100):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if played and CARD in _defns(e, "bz", 0):
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d["player"] == 0 and not played \
                and f"play:{CARD}:0" in keys:
            e.answer([keys.index(f"play:{CARD}:0")])
            played = True
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert CARD in _defns(e, "bz", 0)
    assert len(_tapped_mana(e)) == 9


def test_pilot634_cards_attack_trigger(rules):
    """実カードの攻撃誘発で相手 T001 が墓地へ（パワー0→SBA 破壊）。"""
    e = setup(rules,
              {"bz": [CARD], "graveyard": ["T003", "T003"],
               "mana": ["T008"] * 3,
               "shield": ["T001"] * 5, "deck": ["T001"] * 10},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(30):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d["player"] == 0 \
                and f"attack:{CARD}:player" in keys:
            e.answer([keys.index(f"attack:{CARD}:player")])
        elif kind == "choose_shields":
            assert "T001" not in _defns(e, "bz", 1)
            assert "T001" in _defns(e, "graveyard", 1)
            return
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("choose_shields に到達しなかった")


def test_pilot634_cards_spell_face_knight_magic(rules):
    """実カードの呪文面: -2000 で T001 はパワー0→墓地へ。
    自分のナイト（T1559）がいるため may が出る。may に yes と答える。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T008"] * 4,
               "bz": ["T1559"],
               "shield": ["T001"] * 5, "deck": ["T001"] * 10},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    mays = 0
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d["player"] == 0 and not played \
                and f"play:{CARD}:1" in keys:
            e.answer([keys.index(f"play:{CARD}:1")])
            played = True
        elif kind == "choose_cards":
            # 対象選択: T001 が残っていればそれを、無ければ残りの候補を
            idx = next((i for i, k in enumerate(keys)
                        if k.startswith("bz:T001:")), None)
            e.answer([idx] if idx is not None
                     else list(range(len(keys)))[:1])
        elif kind == "yes_no" and d["player"] == 0:
            mays += 1
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "charge" and d["player"] == 0:
            # 呪文の解決を見届けたら止める
            if played and mays >= 1:
                break
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert mays == 1
    assert "T001" in _defns(e, "graveyard", 1)
    assert CARD in _defns(e, "graveyard", 0)
