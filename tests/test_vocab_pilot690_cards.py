# -*- coding: utf-8 -*-
"""第690弾の実カード側: dmsd20-011《クリスタ ＜ヴォイジャ.Star＞》。

登録形 == 提出形の照合（FORM_001）と、実カードでの実挙動（bz の
クリスタが手札の進化クリーチャーの pay_cost を 3→2 にする）。
実挙動テストは submit による登録後に通る（full_rules は
converted.yaml から読むため）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

FORM_001 = {
    "id": "dmsd20-011", "name": "クリスタ ＜ヴォイジャ.Star＞",
    "types": ["creature", "evolution"], "civs": ["light"],
    "cost": 3, "power": 5000, "mana": 1,
    "races": ["メタリカ", "レインボー・ファントム", "レクスターズ"],
    "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["light"]}]},
    "keywords": ["blocker"],
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"types": ["evolution", "tamaseed"]}},
         "mod": {"cost": -1, "cost_min": 1}},
    ],
    # submit は merge_split で text を rejects 行の公式文に置き換える
    # ため（partial に known キーワードがある場合）、登録形は全角の形。
    "text": ("スター進化：レクスターズまたは光のクリーチャー１体の上に置く。"
             "（このクリーチャーが離れる時、かわりに一番上のカードが離れる）\n"
             "ブロッカー（このクリーチャーをタップして、相手クリーチャーの攻撃先を"
             "このクリーチャーに変更してもよい）\n"
             "自分の進化クリーチャーの召喚コストと、自分のタマシードを使うコストを"
             "それぞれ１少なくする。ただし、コストは０以下にはならない。"),
    "source": {"official": "dmsd20-011", "review": "pending",
               "aliases": ["dmrp21-045"]},
}


def _hand_cid(e, defn):
    return next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == defn)


def test_pilot690_cards_parse():
    from dmsim.cards.defs import load_tables, parse_card
    assert parse_card(FORM_001, load_tables()) is not None


def test_pilot690_cards_pay_cost_evolution_reduced():
    """実カード: bz のクリスタがある時、手札の進化クリーチャー
    T1529 の pay_cost は 3→2。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmsd20-011"], "hand": ["T1529"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_hand_cid(e, "T1529"))["pay_cost"] == 2
