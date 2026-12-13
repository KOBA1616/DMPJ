"""語彙パイロット第606弾: cost_eq_card
（相手が唱えた呪文と同じコストの、進化ではない
クリーチャーを手札から出してもよい、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「相手が呪文を唱えた時」は cast 誘発の subject
  {owner: opp, filter: {types: [spell]}}。
- 「その呪文と同じコスト」は第585・586弾の同値対:
  フィルタの cost_le / cost_ge に {cost_of:
  event.subject} を対に書く。cast 誘発では choose
  {ref: event.subject} の束縛が効かないため、式の中で
  event.subject を直接参照する（第586弾の申し送り）。
- 「進化ではない」は filter の evolution: false
  （登録先例多数）。
- 「手札からバトルゾーンに出してもよい」は may
  [move {select: {zone: hand, owner: you, count: 1},
  to: bz, reason: put}]（原文に召喚が無いため
  play_free でなく move reason: put。第591・599弾）。
検証で判明: 候補が1枚だけの時は選択の決定自体が
提示されず自動で決まる。候補が無くても may の諮問
自体は提示され、yes と答えても何も起きない。
- T1526 ヒズラシィ型: dmr05-039 と同形。
踏み台: T523（コスト3の呪文）/ T003（コスト2の呪文）/
T068（コスト3の非進化クリーチャー）/
T077（コスト3の進化クリーチャー）/
T001（コスト2のクリーチャー）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1526 = ("相手が呪文を唱えた時、その呪文と同じコストを"
             "持つ、進化ではないクリーチャーを１体、自分の"
             "手札からバトルゾーンに出してもよい。")

_EQ = {"cost_of": "event.subject"}

FORM_1526 = {
    "id": "T1526", "name": "T1526 ヒズラシィ型",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 4000, "races": ["ワンダー・トリック", "アンノイズ"],
    "mana": 1, "text": TEXT_1526,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["spell"]}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "evolution": False,
                                        "cost_le": _EQ,
                                        "cost_ge": _EQ},
                             "count": 1},
                  "to": "bz", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot606_parse_and_skeleton():
    d = find(PROTO, "T1526")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1526
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, caster, play_id, may_answer="yes"):
    """自分のターン1 charge から始め、caster が play_id を
    唱え、自分の誘発 may に答え、次の自分の charge 決定で
    止める。戻り値: 自分への may 提示回数。"""
    charges = 0
    prompts = 0
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges += 1
            if charges == 2:
                return prompts
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif d["kind"] == "main" and d["player"] == caster \
                and not played and play_id is not None \
                and f"play:{play_id}" in keys:
            e.answer([keys.index(f"play:{play_id}")])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            e.answer([keys.index(may_answer)] if may_answer in keys
                     else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def _setup(rules, my_hand, opp_hand, opp_mana):
    return setup(rules,
                 {"bz": ["T1526"], "hand": my_hand,
                  "mana": ["T001"] * 3, "shield": ["T001"] * 5},
                 {"hand": opp_hand, "mana": opp_mana,
                  "shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_pilot606_put_same_cost_creature(rules):
    """相手がコスト3の呪文 T523 を唱えると、同じコスト3の
    非進化クリーチャー T068 を手札から出せる。手札の
    コスト3進化 T077 とコスト2の T001 は候補にならない
    （候補1枚のため選択決定は出ず自動で決まる）。"""
    e = _setup(rules, ["T068", "T077", "T001"], ["T523"],
               ["T005", "T001", "T001"])
    prompts = _drive(e, 1, "T523")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T068", "T1526"]
    assert "T077" in _defns(e, "hand", 0)
    assert "T068" not in _defns(e, "hand", 0)


def test_pilot606_put_cost2_on_cost2_spell(rules):
    """相手がコスト2の呪文 T003 を唱えると、コスト2の
    T001 を出せる（コスト3の T068 は候補にならない）。"""
    e = _setup(rules, ["T001", "T068"], ["T003"],
               ["T009", "T001"])
    prompts = _drive(e, 1, "T003")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T001", "T1526"]
    assert "T068" in _defns(e, "hand", 0)


def test_pilot606_evolution_never_offered(rules):
    """対照: 手札がコスト3進化 T077 だけの時は、コスト3の
    呪文を唱えられても may は提示されるが出せる
    クリーチャーは無く、何も出ない。"""
    e = _setup(rules, ["T077"], ["T523"], ["T005", "T001", "T001"])
    prompts = _drive(e, 1, "T523")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T1526"]
    assert "T077" in _defns(e, "hand", 0)


def test_pilot606_decline(rules):
    """対照: may を断れば何も出ない。"""
    e = _setup(rules, ["T068"], ["T523"], ["T005", "T001", "T001"])
    prompts = _drive(e, 1, "T523", may_answer="no")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T1526"]
    assert "T068" in _defns(e, "hand", 0)


def test_pilot606_own_cast_does_not_trigger(rules):
    """対照: 自分が呪文を唱えても誘発しない
    （subject の owner: opp）。"""
    e = setup(rules,
              {"bz": ["T1526"], "hand": ["T523", "T068"],
               "mana": ["T005", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 0, "T523")
    assert prompts == 0
    assert _defns(e, "bz", 0) == ["T1526"]
    assert "T068" in _defns(e, "hand", 0)
