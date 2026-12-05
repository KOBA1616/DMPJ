"""第633弾 distinct_races の実カードテスト。
dm23bd6-026《偽りの名 13 / 種族選別》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot633.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias 3件畳み込み）。
実挙動は T1558 型と同形で、実カードで次を確認する。
- 呪文面は play:dm23bd6-026:1 で唱える
- T001（テスト）を選んだ後、T005（テスト）は選択肢から消える
- 種族の異なる T001 と T068 は両方選べて手札へ、残りは山札の下へ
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

CARD = "dm23bd6-026"

TEXT_026 = ("偽りの名 13: ワールド・ブレイカー（このクリーチャーは相手のシールドをすべてブレイクする） ／ "
            "種族選別: 自分の山札の上から３枚を表向きにし、その中から異なる種族を持つクリーチャーを好きな数選ぶ。それらを手札に加え、残りを好きな順序で山札の下に置く。")

FORM_026 = {
    "id": CARD,
    "faces": [
        {"name": "偽りの名 13", "types": ["creature"],
         "civs": ["nature"], "cost": 10, "power": 24000,
         "races": ["アンノウン"], "keywords": ["world_breaker"]},
        {"name": "種族選別", "types": ["spell"],
         "civs": ["nature"], "cost": 3,
         "spell": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 3, "look": True, "count": "all"},
              "as": "pile"},
             {"op": "move",
              "select": {"ref": "pile", "filter": {"types": ["creature"]},
                         "count": "any", "distinct_races": True,
                         "look": True},
              "to": "hand", "reason": "return"},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "deck", "position": "bottom", "reason": "put",
              "order": "choose"},
         ]},
    ],
    "mana": 1,
    "text": TEXT_026,
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot633_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_026
    assert d["source"]["aliases"] == ["dm22ex1-053", "dmex04-057",
                                      "dmex16-082"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, picks, limit=600):
    """呪文面を唱え、選択を picks で進め、自分の2回目の charge で止める。
    戻り値: 各 choose_cards 決定の option key 一覧。"""
    charges = 0
    played = False
    seen = []
    pick_i = 0
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d["player"] == 0:
            charges += 1
            if charges == 2:
                return seen
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "main" and d["player"] == 0 and not played \
                and f"play:{CARD}:1" in keys:
            e.answer([keys.index(f"play:{CARD}:1")])
            played = True
        elif kind == "choose_cards":
            seen.append(list(keys))
            if pick_i < len(picks):
                want = picks[pick_i]
                pick_i += 1
                idx = next((i for i, k in enumerate(keys)
                            if k.startswith(f"deck:{want}:")), None)
                assert idx is not None, f"{want} が選択肢に無い: {keys}"
                e.answer([idx])
            else:
                e.answer([])
        elif kind == "order_cards":
            e.answer(list(range(len(keys))))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def _setup(rules, deck):
    return setup(rules,
                 {"hand": [CARD], "mana": ["T001"] * 3,
                  "shield": ["T001"] * 5, "deck": deck},
                 {"shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_pilot633_cards_same_race_excluded(rules):
    """実カードで T001 を選ぶと T005 は選択肢から消える。"""
    e = _setup(rules, ["T068", "T005", "T001"])
    seen = _drive(e, ["T001"])
    assert len(seen) >= 2
    second = seen[1]
    assert any(k.startswith("deck:T068:") for k in second)
    assert not any(k.startswith("deck:T005:") for k in second)
    assert "T001" in _defns(e, "hand", 0)
    assert _defns(e, "deck", 0)[-2:] == ["T005", "T068"]


def test_pilot633_cards_two_distinct_races(rules):
    """実カードで種族の異なる2枚を両方選べる。"""
    e = _setup(rules, ["T005", "T068", "T001"])
    seen = _drive(e, ["T001", "T068"])
    assert len(seen) == 2
    assert "T001" in _defns(e, "hand", 0)
    assert "T068" in _defns(e, "hand", 0)
    assert _defns(e, "deck", 0)[-1] == "T005"
    assert CARD in _defns(e, "graveyard", 0)
