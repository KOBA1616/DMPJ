# -*- coding: utf-8 -*-
"""第707弾の登録形テスト: dmr16g-028 熱血龍 スリリング・ジェット
（第741ラウンド）

FORM_001 は T1689 と同一の CIP 誘発1件（mill 3枚＋ドラゴン数で breaks_add）
で、id・name・text は公式のもの。alias なし。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot707 import (  # noqa: E402
    FORM_T1689, _defns, _run_attack)

FORM_001 = dict(copy.deepcopy(FORM_T1689))
FORM_001["id"] = "dmr16g-028"
FORM_001["name"] = "熱血龍 スリリング・ジェット(DMR16極 28/54)"


def test_cards707_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmr16g-028" in rules.cards, "dmr16g-028 が登録されていない"
    d = rules.cards["dmr16g-028"]
    assert d.name == FORM_001["name"] and d.cost == 6
    assert d.text == FORM_001["text"]
    # speed_attacker のキーワード展開が static を先頭に追加する。
    assert len(d.abilities) == 2
    assert d.abilities[0] == {"kind": "static", "affects": "self",
                              "mod": {"allow": ["attack_summoning_sick"]},
                              "keyword": "speed_attacker"}
    assert d.abilities[1]["kind"] == "trigger"
    # mill は読み込み時に move（山札の上から from_top 枚を墓地へ）へ展開される。
    assert d.abilities[1]["effect"][0] == {
        "op": "move",
        "select": {"zone": "deck", "owner": "you", "from_top": 3},
        "to": "graveyard", "reason": "put", "as": "m"}
    parse_card(FORM_001, load_tables())


def test_cards707_real_card_mill_two_dragons(rules):
    """実カード dmr16g-028 でも、ドラゴン2枚のミルで3ブレイクになる。"""
    from tests.conftest import setup
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmr16g-028"], "mana": ["T005"] * 6,
               "deck": ["T598", "T001", "T532"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
            continue
        if kind == "main":
            hit = next((i for i, k in enumerate(keys)
                        if k in ("play:dmr16g-028", "summon:dmr16g-028")),
                       None)
            if hit is not None:
                e.answer([hit])
            else:
                e.answer([keys.index("pass")])
            continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
            continue
        if kind == "attack" and e.s.active == 0:
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:dmr16g-028:player")), None)
            if hit is not None:
                e.answer([hit])
                attacked = True
                continue
        if kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                     else list(range(d.get("min", 0))))
            continue
        if kind == "choose_shields":
            e.answer(list(range(d["min"])))
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert attacked, "攻撃できなかった"
    assert sorted(_defns(e, "graveyard", 0)) == ["T001", "T532", "T598"], \
        _defns(e, "graveyard", 0)
    assert _defns(e, "shield", 1) == ["T001"] * 2, _defns(e, "shield", 1)
