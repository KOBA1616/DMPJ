"""第657弾 battle_result_replacement の実カードテスト。
promoy5-036《無敵巨兵パラディーンＳ》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot657.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1585 型と同形で、実カードで次を確認する。
- バトルに負けた相手クリーチャーは、置換を適用すると墓地へ行かず
  持ち主の手札へ戻る
- 置換を辞退すると通常どおり墓地へ行く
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

CARD = "promoy5-036"

FORM_036 = {
    "id": CARD, "name": "無敵巨兵パラディーンＳ",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 1, "power": 4000,
    "races": ["グレートメカオー"], "mana": 1,
    "text": ("進化-自分のグレートメカオー１体の上に置く。クリーチャーが、"
             "このクリーチャーとのバトルに負けて破壊される時、そのクリーチャーを"
             "墓地に置くかわりに持ち主の手札に戻してもよい。"),
    "evolve_from": {"races": ["グレートメカオー"]},
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "battle": True, "opponent": "self"},
         "optional": True,
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "hand", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot657_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_036
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, apply_replace):
    e = setup(rules,
              {"bz": ["T1172"], "hand": [CARD], "mana": ["T1482"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    attacked = False
    replaced = False
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4 and replaced:
            assert CARD in _defns(e, "bz", 0), _defns(e, "bz", 0)
            assert "T001" not in _defns(e, "bz", 1), _defns(e, "bz", 1)
            if apply_replace:
                assert "T001" not in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                assert _defns(e, "hand", 1).count("T001") >= 1, _defns(e, "hand", 1)
            else:
                assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
            return
        if kind == "choose_replacement":
            assert attacked, "置換の諮問が攻撃前に出た"
            if apply_replace:
                hit = [i for i, k in enumerate(keys) if k.startswith("replace:")]
                assert hit, keys
                e.answer(hit[:1])
            else:
                assert "decline" in keys, keys
                e.answer([keys.index("decline")])
            replaced = True
        elif kind == "main" and d["player"] == 0:
            if e.s.turn == 1 and not played and f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
                played = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            hit = [i for i, k in enumerate(keys) if "T1172" in k]
            e.answer(hit[:1] if hit else list(range(d["min"])))
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 3 and f"attack:{CARD}:T001" in keys:
                e.answer([keys.index(f"attack:{CARD}:T001")])
                attacked = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if e.s.turn == 2 and "attack:T001:player" in keys:
                e.answer([keys.index("attack:T001:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("置換の解決を確認できなかった")


def test_pilot657_cards_battle_result_replacement_apply(rules):
    """置換を適用すると、バトルに負けた T001 は相手の手札へ戻る。"""
    _run(rules, apply_replace=True)


def test_pilot657_cards_battle_result_replacement_decline(rules):
    """置換を辞退すると、バトルに負けた T001 は墓地へ行く。"""
    _run(rules, apply_replace=False)
