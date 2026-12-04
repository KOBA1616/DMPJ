"""語彙パイロット第581弾の実カード parse テスト（ラウンド615で登録）。

hand_summon_condition 家族:
- dmrp02-s01 バレット・ザ・シルバー: 相手のターンの終わりに、
  そのターン相手がクリーチャーを３体以上召喚していれば、
  手札からバトルゾーンに出してもよい。W・ブレイカー。
  出た時または攻撃する時、山札の上から１枚目を表向きにし、
  ジョーカーズ・クリーチャーなら出す、それ以外なら手札に加える。
実挙動は踏み台の proto（T001 / T068）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_REVEAL = [
    {"op": "choose",
     "select": {"zone": "deck", "owner": "you", "from_top": 1,
                "look": True, "count": 1},
     "as": "t"},
    {"op": "if",
     "cond": {"exists": {"ref": "t",
                         "filter": {"types": ["creature"],
                                    "race_has": "ジョーカーズ"}}},
     "then": [{"op": "play_free",
               "select": {"ref": "t", "count": "all"}}],
     "else": [{"op": "move",
               "select": {"ref": "t", "count": "all"},
               "to": "hand", "reason": "draw"}]}]

FORM = {
    "id": "dmrp02-s01", "name": "バレット・ザ・シルバー",
    "types": ["creature"], "civs": ["zero"], "cost": 8,
    "power": 8000, "races": ["ジョーカーズ"], "mana": 1,
    "keywords": ["double_breaker"],
    "text": ("相手のターンの終わりに、そのターン相手が"
             "クリーチャーを３体以上召喚していれば、"
             "このクリーチャーを手札からバトルゾーンに"
             "出してもよい。\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "このクリーチャーがバトルゾーンに出た時または"
             "攻撃する時、自分の山札の上から１枚目を表向きに"
             "する。それがジョーカーズ・クリーチャーなら、"
             "バトルゾーンに出す。それ以外なら、手札に加える。"),
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "turn_end", "player": "opp"},
         "if": {"cmp": [{"turn_count": {"kind": "summon",
                                         "owner": "opp"}}, ">=", 3]},
         "effect": [
             {"op": "may",
              "body": [{"op": "play_free",
                        "select": {"ref": "self", "count": 1}}]}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": _REVEAL},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": _REVEAL}],
}


def test_s01_registered_form():
    d = find(CONV, "dmrp02-s01")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["promoy17-099"]
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def test_s01_hand_trigger_after_three_summons():
    """実カード: 相手が３体召喚したターンの終わりに手札から
    出て、CIP で山札の上のジョーカーズ（T068）も出る。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmrp02-s01"], "shield": ["T001"] * 5},
              {"hand": ["T001"] * 3, "mana": ["T001"] * 6,
               "shield": ["T001"] * 5},
              filler="T068", deck_size=6, deck_left=[3, None])
    offered = False
    left = [3]
    own_charges = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0:
            own_charges += 1
            if own_charges >= 2:
                break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            offered = True
            e.answer([keys.index("yes")])
        elif d["kind"] == "main" and d["player"] == 1:
            plays = [k for k in keys if k.startswith("play:T001")]
            if plays and left[0] > 0:
                left[0] -= 1
                e.answer([keys.index(plays[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert offered
    assert sorted(_defns(e, "bz", 0)) == ["T068", "dmrp02-s01"]
    assert "dmrp02-s01" not in _defns(e, "hand", 0)
    assert sorted(_defns(e, "bz", 1)) == ["T001"] * 3


def test_s01_no_offer_after_two_summons():
    """実カード対照: 相手の召喚が２体なら提示されない。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmrp02-s01"], "shield": ["T001"] * 5},
              {"hand": ["T001"] * 2, "mana": ["T001"] * 6,
               "shield": ["T001"] * 5},
              filler="T068", deck_size=6, deck_left=[3, None])
    offered = False
    left = [2]
    own_charges = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0:
            own_charges += 1
            if own_charges >= 2:
                break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            offered = True
            e.answer([keys.index("yes")])
        elif d["kind"] == "main" and d["player"] == 1:
            plays = [k for k in keys if k.startswith("play:T001")]
            if plays and left[0] > 0:
                left[0] -= 1
                e.answer([keys.index(plays[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert not offered
    assert "dmrp02-s01" in _defns(e, "hand", 0)
    assert _defns(e, "bz", 0) == []
