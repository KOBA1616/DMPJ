# -*- coding: utf-8 -*-
"""第691弾の実カード側: dm26rp3-td003《王道の弾丸 ジョリー・ザ・ジョニー》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（bz の
実カードが手札のジョーカーズの pay_cost を軽減する）。
実挙動テストは submit による登録後に通る（full_rules は
converted.yaml から読むため）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

JOKERS_SUM = {"sum": [{"count": {"zone": "bz", "owner": "you",
                                 "filter": {"races": ["ジョーカーズ"]}}},
                      {"count": {"zone": "mana", "owner": "you",
                                 "filter": {"races": ["ジョーカーズ"]}}}]}

FORM_001 = {
    "id": "dm26rp3-td003",
    "name": "王道の弾丸 ジョリー・ザ・ジョニー(DM26RP3 TD3/TD5)",
    "types": ["creature"], "civs": ["zero"],
    "cost": 11, "power": 16000, "mana": 1,
    "races": ["ジョーカーズ"],
    "keywords": ["g_strike", "triple_breaker"],
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"types": ["creature"],
                                "race_has": "ジョーカーズ"}},
         "mod": {"cost": {"amount": -1, "count": copy.deepcopy(JOKERS_SUM)},
                 "cost_min": 1}},
        {"kind": "static",
         "affects": {"owner": "you", "zone": "bz",
                     "filter": {"types": ["creature"],
                                "race_has": "ジョーカーズ"},
                     "other": True},
         "mod": {"power": 4000}},
        {"kind": "static",
         "affects": {"ref": "self"},
         "mod": {"allow": ["attack_player"]}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "if": {"cmp": [copy.deepcopy(JOKERS_SUM), ">=", 5]},
         "effect": [
             {"op": "choose_civ", "as": "c"},
             {"op": "modify", "dynamic": True,
              "select": {"owner": "opp", "zone": "hand",
                         "filter": {"types": ["spell"],
                                    "civs": {"declared": "c"}}},
              "duration": "end_of_turn",
              "mod": {"deny": ["cast"]}},
         ]},
    ],
    # merge_split が走るため text は rejects 行の公式文そのまま。
    "text": ("{GS} G・ストライク\n"
             "自分の、ジョーカーズとマナゾーンにあるジョーカーズ・カード１つにつき、"
             "このクリーチャーの召喚コストを１少なくする。ただしコストは０以下にならない。\n"
             "自分の他のジョーカーズすべてのパワーを+4000する。\n"
             "このクリーチャーは、出たターンに相手プレイヤーを攻撃できる。\n"
             "T・ブレイカー\n"
             "このクリーチャーが出た時、自分の、ジョーカーズとマナゾーンにあるジョーカーズ・"
             "カードが合計５つ以上なら、文明を１つ選ぶ。このターン、相手はその文明を持つ呪文を唱えられない。"),
    "source": {"official": "dm26rp3-td003", "review": "pending"},
}


def _hand_cid(e, defn):
    return next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == defn)


def test_pilot691_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot691_cards_pay_cost_reduced_by_real_card():
    """実カード: bz のジョリーが手札のジョーカーズ（T1638）の
    pay_cost を軽減する（bz 3＋マナ 2＝5体で 11→6）。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm26rp3-td003", "T1639", "T1639"],
               "mana": ["T1639", "T1639"],
               "hand": ["T1638"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_hand_cid(e, "T1638"))["pay_cost"] == 6
