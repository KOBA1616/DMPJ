# -*- coding: utf-8 -*-
"""第698弾の登録形テスト: dmrp22-029 大青守星 イマムーソー（第732ラウンド）

FORM_001 は T1677 と同一の能力2件（タマシード条件コスト軽減＋
battle_indestructible {when: blocking}）で、id・name・text は公式のもの。
alias なし。G・ストライク／ブロッカーは keywords 展開で付く。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot698 import (  # noqa: E402
    BLOCK_STATIC, COST_STATIC, _bz_defns, _defns, _generic)

FORM_001 = {
    "id": "dmrp22-029", "name": "大青守星 イマムーソー",
    "types": ["creature"], "civs": ["light"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["メタリカ", "レクスターズ"],
    "keywords": ["g_strike", "blocker"],
    "abilities": [copy.deepcopy(COST_STATIC),
                  copy.deepcopy(BLOCK_STATIC)],
    "text": ("{GS} G・ストライク（このクリーチャーを自分のシールドゾーンから"
             "手札に加える時、相手に見せ、相手のクリーチャーを１体選んでもよい。"
             "このターン、そのクリーチャーは攻撃できない）\n"
             "自分のタマシードがあれば、このクリーチャーの召喚コストを２少なくする。\n"
             "ブロッカー（このクリーチャーをタップして、相手クリーチャーの攻撃先を"
             "このクリーチャーに変更してもよい）\n"
             "ブロック中、このクリーチャーは破壊されない。"),
}


def test_cards698_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmrp22-029" in rules.cards, "dmrp22-029 が登録されていない"
    d = rules.cards["dmrp22-029"]
    assert d.name == FORM_001["name"] and d.cost == 5 and d.power == 4000
    assert d.text == FORM_001["text"]
    assert any(a.get("mod", {}).get("battle_indestructible", {}).get("when") == "blocking"
               for a in d.abilities if a["kind"] == "static")
    parse_card(FORM_001, load_tables())


def test_cards698_real_card_blocking_survives():
    """実カード dmrp22-029 でもブロック中はパワー負けで破壊されない。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmrp22-029"], "shield": ["T001"] * 5},
              {"bz": ["T1679"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 0:
            t1679 = [c for c in e.bz_tops(1)
                     if e.s.cards[c].defn == "T1679"]
            if t1679 and e.s.cards[t1679[0]].tapped:
                break
            e.answer([keys.index("pass")])
        elif kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "attack" and d.get("player") == 1 \
                and "attack:T1679:player" in keys:
            e.answer([keys.index("attack:T1679:player")])
        elif kind == "block" and d.get("player") == 0:
            tgt = [k for k in keys if "dmrp22-029" in k]
            assert tgt, f"ブロックの選択肢に dmrp22-029 が無い: {keys}"
            e.answer([keys.index(tgt[0])])
        elif kind == "attack" and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    assert "dmrp22-029" in _bz_defns(e, 0)
    assert "T1679" in _bz_defns(e, 1)
