# -*- coding: utf-8 -*-
"""第699弾の登録形テスト: dmc56-014 超竜騎神ボルガウルジャック（第733ラウンド）

FORM_001 は T1681 と同一の能力2件（ティラノ・ドレイク上に置いた時の CIP
破壊＋攻撃時の下ドラゴン条件破壊）で、id・name・text は公式のもの。
alias dm22-004 / dmc47-007 / dmc53-017 を source.aliases に畳み込み。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402
from tests.test_vocab_pilot699 import FORM_1681, _defns  # noqa: E402

FORM_001 = dict(copy.deepcopy(FORM_1681))
FORM_001["id"] = "dmc56-014"
FORM_001["name"] = "超竜騎神ボルガウルジャック"
# 登録形の text は公式の「進化-」（ハイフン）。提出形の「進化―」（長音）は
# submit が公式生 text へ正規化した（第731弾と同じ扱い）。
FORM_001["text"] = FORM_001["text"].replace("進化―", "進化-", 1)


def test_cards699_parse():
    from dmsim.cards.defs import load_tables, parse_card
    rules = full_rules()
    assert "dmc56-014" in rules.cards, "dmc56-014 が登録されていない"
    d = rules.cards["dmc56-014"]
    assert d.name == FORM_001["name"] and d.cost == 7 and d.power == 8000
    assert d.text == FORM_001["text"]
    # パース後の abilities はキーワード展開を含む: trigger 2件＋double_breaker の static 1件。
    assert len(d.abilities) == 3
    assert sum(1 for a in d.abilities if a["kind"] == "trigger") == 2
    assert d.source.get("aliases") == ["dm22-004", "dmc47-007", "dmc53-017"]
    parse_card(FORM_001, load_tables())


def test_cards699_real_card_cip_and_attack():
    """実カード dmc56-014 でも CIP 破壊と攻撃時破壊が働く。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["T532"], "hand": ["dmc56-014", "T1587"],
               "mana": ["T615"] * 7 + ["T1065"] * 2,
               "shield": ["T001"] * 5},
              {"hand": [], "bz": ["T001", "T619"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = {"t1587": False, "card": False, "attacked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4:
            assert "dmc56-014" in _defns(e, "bz", 0), _defns(e, "bz", 0)
            assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
            assert "T619" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
            assert len(_defns(e, "shield", 1)) == 3
            return
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if not played["t1587"] and "play:T1587" in keys:
                e.answer([keys.index("play:T1587")])
                played["t1587"] = True
            elif not played["card"] and "play:dmc56-014" in keys:
                e.answer([keys.index("play:dmc56-014")])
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
            want = "T001"
            hit = [i for i, k in enumerate(keys) if want in k]
            e.answer([hit[0] if hit else 0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 3 and not played["attacked"] \
                    and "attack:dmc56-014:player" in keys:
                e.answer([keys.index("attack:dmc56-014:player")])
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
            _generic(d, keys, e)
    raise AssertionError("ターン4の照合に到達しなかった")
