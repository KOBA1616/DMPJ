"""語彙パイロット第559弾の実カード parse テスト（ラウンド593で登録）。

draw_until_count 家族:
- dm24ex3-rp1s03 楽識の夜 フミビロム: ハイパー面の攻撃誘発
  「手札が５枚より少なければ、５枚になるまでカードを引いてもよい」
  （差分式 {sum: [5, {mul: [-1, {count: hand}]}]} のドロー）。
実挙動は proto の踏み台役（T001）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_S03 = {
    "id": "dm24ex3-rp1s03", "name": "楽識の夜 フミビロム",
    "types": ["creature"], "civs": ["water"], "cost": 3,
    "power": 3000, "races": ["デーモン・コマンド", "超化獣"],
    "mana": 1, "hyper": True,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"power": 6000}, "if": {"hyper": True}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you", "other": True,
                     "filter": {"types": ["creature"]}},
         "mod": {"grant": ["powered_breaker"],
                 "power": {"amount": 1000,
                           "count": {"zone": "hand", "owner": "you"}}},
         "if": {"is_turn": "you"}},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["double_breaker"]}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "if": {"all": [{"hyper": True},
                        {"cmp": [{"count": {"zone": "hand",
                                            "owner": "you"}}, "<", 5]}]},
         "effect": [{"op": "may", "body": [
             {"op": "draw",
              "count": {"sum": [5, {"mul": [-1,
                                            {"count": {"zone": "hand",
                                                       "owner": "you"}}]}]}}]}]},
    ],
    "text": ("自分のターン中、自分の他のクリーチャーすべてに"
             "「パワード・ブレイカー」を与え、自分の手札１枚につき、"
             "それらのパワーを+1000する。\n"
             "ハイパー化：自分の他のクリーチャーを１体タップする。"),
}


def test_s03_parse_and_skeleton():
    d = find(CONV, "dm24ex3-rp1s03")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_S03
    parse_card(d, TABLES)


def test_s03_hyper_attack_draws_until_five():
    """実カード: ハイパー解放して攻撃すると手札が5枚になるまで引く。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["dm24ex3-rp1s03", "T001"], "hand": ["T001"],
               "shield": ["T001"] * 5},
        "p1": {"shield": ["T001"] * 5},
        "seed": 593})
    may_count = 0
    attacked = False
    released = False
    hand_atk = None
    deck_atk = None
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if not released and d["kind"] == "main" \
                and "hyper:dm24ex3-rp1s03" in keys:
            e.answer([keys.index("hyper:dm24ex3-rp1s03")])
            released = True
        elif d["kind"] == "attack" and not attacked \
                and "attack:dm24ex3-rp1s03:player" in keys:
            hand_atk = len(e.zlist("hand", 0))
            deck_atk = len(e.zlist("deck", 0))
            e.answer([keys.index("attack:dm24ex3-rp1s03:player")])
            attacked = True
        elif d["kind"] == "yes_no" and attacked:
            may_count += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if attacked and d["kind"] == "charge":
            break
    assert released and attacked
    assert hand_atk == 1
    assert may_count == 1
    assert len(e.zlist("hand", 0)) == 5
    assert len(e.zlist("deck", 0)) == deck_atk - 4
