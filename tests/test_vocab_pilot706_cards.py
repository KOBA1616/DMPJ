# -*- coding: utf-8 -*-
"""第706弾の登録形テスト: dmc66-018 陽炎の守護者ブルー・メルキス（第740ラウンド）

FORM_001 は T1688 と同一の 1 ability（ブレイク置換: play_free で束の中の
S・トリガー呪文をすべて唱え、残りを手札へ）で、id・name・text は公式のもの。
alias dm10-s09 を source.aliases に畳み込み（同名・同文明・同コスト・
同パワー・同種族。text は「表向きにする。それが〜呪文なら〜」と単数形だが、
シールド1枚＝1枚のため dmc66-018 版の「すべて」と機械的に同一）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.test_vocab_pilot706 import (  # noqa: E402
    FORM_T1688, _defns)

FORM_001 = dict(copy.deepcopy(FORM_T1688))
FORM_001["id"] = "dmc66-018"
FORM_001["name"] = "陽炎の守護者ブルー・メルキス"


def test_cards706_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmc66-018" in rules.cards, "dmc66-018 が登録されていない"
    d = rules.cards["dmc66-018"]
    assert d.name == FORM_001["name"] and d.cost == 6
    assert d.text == FORM_001["text"]
    # double_breaker のキーワード展開が static を先頭に追加する（第690・701弾）。
    assert len(d.abilities) == 2
    assert d.abilities[0] == {"kind": "static", "affects": "self",
                              "mod": {"breaks": 2}, "keyword": "double_breaker"}
    assert d.abilities[1]["kind"] == "replace"
    assert d.source.get("aliases") == ["dm10-s09"]
    parse_card(FORM_001, load_tables())


def _run_real(rules, opp_shields, max_steps=400):
    """dmc66-018 で相手プレイヤーを攻撃し、T960 と T001 のシールドを
    ブレイクする。相手ターン開始で返す。"""
    from tests.conftest import setup
    from tests.test_vocab_pilot706 import _tap_mana
    e = setup(rules,
              {"bz": ["dmc66-018"],
               "mana": ["T004", "T004", "T003", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": opp_shields},
              filler="T001", deck_size=20)
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.turn >= 2:
            return e, attacked
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and e.s.active == 0:
            hit = next((i for i, k in enumerate(keys)
                        if k.startswith("attack:dmc66-018:player")), None)
            if hit is not None:
                _tap_mana(e, 0)
                e.answer([hit])
                attacked = True
                continue
        if kind == "block":
            e.answer([keys.index("no_block")] if "no_block" in keys
                      else list(range(d.get("min", 0))))
            continue
        if kind == "choose_shields":
            defns = [e.s.cards[o["cid"]].defn for o in d["options"]]
            picks = []
            for want in ("T960", "T001"):
                i = next(i for i, dn in enumerate(defns)
                         if dn == want and i not in picks)
                picks.append(i)
            e.answer(picks)
            continue
        if kind == "choose_replacement":
            hit = next(i for i, k in enumerate(keys)
                       if k.startswith("replace:dmc66-018:"))
            e.answer([hit])
            continue
        if kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手ターン開始に到達しなかった")


def test_cards706_real_card_break_casts_strigger():
    """実カード dmc66-018 でも、ブレイクした T960 は唱えられて持ち主の
    墓地へ、T001 は持ち主の手札へ行き、自分のマナはアンタップされる。"""
    rules = full_rules()
    e, attacked = _run_real(rules, ["T960", "T001", "T001", "T001", "T001"])
    assert attacked, "攻撃できなかった"
    assert _defns(e, "shield", 1) == ["T001"] * 3, _defns(e, "shield", 1)
    assert sorted(_defns(e, "hand", 1)) == ["T001", "T001"], _defns(e, "hand", 1)
    assert _defns(e, "graveyard", 1) == ["T960"], _defns(e, "graveyard", 1)
    assert all(not e.s.cards[c].tapped for c in e.zlist("mana", 0)), \
        "T960 の効果で自分のマナがアンタップされていない"
