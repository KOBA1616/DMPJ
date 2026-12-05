"""第636弾 battle_win_cost_reference_mana の実カードテスト。
dm26ex3-071《帝哲人＜声出していけヨ！＞》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot636.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias 2件畳み込み）。
実挙動は T1561 型と同形で、実カードで次を確認する。
- 召喚したターンにマッハファイターでアンタップの相手クリーチャーを攻撃できる
  （プレイヤーへの攻撃は召喚酔いで出ない）。ドラゴンの2倍で勝つ
- ハイパー解放ありのバトル勝利で may に yes し、山札の上2枚がマナへ行く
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

CARD = "dm26ex3-071"

MACH_EFFECT = [
    {"op": "modify", "select": {"ref": "self"},
     "mod": {"allow": [{"action": "attack_creature",
                        "other": {"tapped": False}}]},
     "duration": "end_of_turn"},
]

DRAGON_ATK_EFFECT = [
    {"op": "modify", "select": {"ref": "subject"},
     "mod": {"double_power": True}, "duration": "end_of_turn"},
]

DRAGON_DEF_EFFECT = [
    {"op": "modify", "select": {"ref": "event.opponent"},
     "mod": {"double_power": True}, "duration": "end_of_turn"},
]

BATTLE_WIN_EFFECT = [
    {"op": "may",
     "body": [{"op": "move",
               "select": {"zone": "deck", "owner": "you",
                          "from_top": {"cost_of": "event.opponent"}},
               "to": "mana", "reason": "put"}]},
]

FORM_071 = {
    "id": CARD, "name": "帝哲人＜声出していけヨ！＞",
    "types": ["creature"], "civs": ["nature"],
    "cost": 5, "power": 5000,
    "races": ["ジュラシック・コマンド・ドラゴン"], "mana": 1,
    "hyper": True,
    "text": ("マッハファイター（このクリーチャーは、出たターンの間、タップまたはアンタップしているクリーチャーを攻撃できる）\n"
             "自分のドラゴンがバトルする時、このターン、そのクリーチャーのパワーを２倍にする。\n"
             "Zラッシュ（シールドが離れたら、次の自分のターンのはじめまで、このクリーチャーのハイパーモードを解放する）"),
    "keywords": ["z_rush"],
    "abilities": [
        {"kind": "static", "affects": "self", "mod": {"power": 3000},
         "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": MACH_EFFECT},
        {"kind": "trigger",
         "when": {"event": "battle_start",
                  "subject": {"owner": "you",
                              "filter": {"race_has": "ドラゴン"}}},
         "effect": DRAGON_ATK_EFFECT},
        {"kind": "trigger",
         "when": {"event": "battle_start",
                  "opponent": {"owner": "you",
                               "filter": {"race_has": "ドラゴン"}}},
         "effect": DRAGON_DEF_EFFECT},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["double_breaker"]}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "if": {"hyper": True},
         "effect": BATTLE_WIN_EFFECT},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot636_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_071
    parse_card(d, TABLES)
    assert d["source"]["aliases"] == ["dm26ex3-sec019", "dm26ex3-sec019cho"]
    assert find(REAL_Y, CARD) is None


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def test_pilot636_cards_mach_fighter_summon_attack(rules):
    """実カードを召喚したターンに、アンタップの相手 T001 を攻撃できる（マッハ
    ファイター。プレイヤーへの攻撃選択肢は召喚酔いで出ない）。ドラゴンの2倍で
    勝ち、T001 が墓地へ行く。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T001"] * 5,
               "shield": ["T001"] * 5, "deck": ["T001"] * 10},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    attacked = False
    for _ in range(100):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if attacked and "T001" in _defns(e, "graveyard", 1):
            assert CARD in _defns(e, "bz", 0)
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d["player"] == 0 and not played \
                and f"play:{CARD}" in keys:
            e.answer([keys.index(f"play:{CARD}")])
            played = True
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0 and played \
                and not attacked:
            assert f"attack:{CARD}:T001" in keys, keys
            assert f"attack:{CARD}:player" not in keys, keys
            e.answer([keys.index(f"attack:{CARD}:T001")])
            attacked = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("バトルの解決を確認できなかった")


def test_pilot636_cards_battle_win_mana_with_hyper(rules):
    """実カードのハイパー解放ありバトル勝利: T001 でシールドを割って解放し、
    実カードで相手 T001 に勝つ。may に yes で山札の上2枚がマナへ行く。
    may 時点のパワーは 16000（ハイパー 8000 の2倍）。"""
    e = setup(rules,
              {"bz": [CARD, "T001"], "deck": ["T001", "T030", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == CARD)
    phase = 0
    a_done = False
    attacked = False
    saw_yesno = False
    power_at_may = None
    hyper_at_may = None
    for _ in range(300):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if len(e.zlist("mana", 0)) >= 2:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "yes_no":
            saw_yesno = True
            power_at_may = e.chars_ro(cid)["power"]
            hyper_at_may = e.is_hyper(cid)
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif kind == "attack" and d["player"] == 0:
            if phase == 0:
                e.answer([keys.index("pass")])
                phase = 1
            elif phase == 2 and not a_done:
                e.answer([keys.index("attack:T001:player")])
                a_done = True
            elif phase == 2 and not attacked:
                e.answer([keys.index(f"attack:{CARD}:T001")])
                attacked = True
            else:
                e.answer([keys.index("pass")] if "pass" in keys
                         else list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            e.answer([keys.index("attack:T001:player")])
            phase = 2
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert saw_yesno
    assert hyper_at_may is True
    assert power_at_may == 16000
    assert sorted(_defns(e, "mana", 0)) == ["T001", "T030"]
    assert "T001" in _defns(e, "graveyard", 1)
    assert CARD in _defns(e, "bz", 0)
