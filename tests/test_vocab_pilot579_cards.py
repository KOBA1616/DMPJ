"""語彙パイロット第579弾の実カード parse テスト（ラウンド613で登録）。

entered_turn_attack 家族:
- dmbd11-d05 バーバーパパ: J・O・E 2、出たターンに相手
  プレイヤーを攻撃できる（player_rush の self 形）、攻撃時に
  相手クリーチャーとバトルさせてもよい。W・ブレイカー。
実挙動は踏み台の proto（T001 / T1090 / T1091）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM = {
    "id": "dmbd11-d05", "name": "バーバーパパ",
    "types": ["creature"], "civs": ["fire"], "cost": 7,
    "power": 7000, "races": ["ジョーカーズ"], "mana": 1,
    "keywords": ["double_breaker"],
    "text": ("Ｊ・Ｏ・Ｅ ２ (このクリーチャーを、コストを２少なくして"
             "召喚してもよい。そうしたら、このターンの終わりに、"
             "これを自分の山札の一番下に置く。下に置いたら、"
             "カードを１枚引く)\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "このクリーチャーは、バトルゾーンに出たターン、"
             "相手プレイヤーを攻撃できる。\n"
             "このクリーチャーが攻撃する時、相手のクリーチャーを"
             "１体選んでもよい。その選んだクリーチャーと"
             "このクリーチャーをバトルさせる。"),
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": 2,
                                "then": "deck_bottom_draw"}}},
        {"kind": "static", "affects": "self",
         "if": {"exists": {"ref": "self",
                           "filter": {"entered_this_turn": True}}},
         "mod": {"player_rush": True}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "force_battle",
                   "a": {"ref": "self"},
                   "b": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1}}]}]}],
}


def test_d05_registered_form():
    d = find(CONV, "dmbd11-d05")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dmbd03-013", "dmrp03-047",
                                      "promoy16-029"]
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, stop, joe=False):
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if stop(e, d):
            return d
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            e.answer([keys.index("yes" if joe else "no")])
        elif d["kind"] == "charge":
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            hit = next((k for k in keys
                        if k == "play:dmbd11-d05"), None)
            e.answer([keys.index(hit)] if hit
                     else [keys.index("pass")])
        elif d["kind"] == "attack":
            e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止条件に到達しなかった")


def test_d05_player_rush_on_entry_turn():
    """実カード: 出たターンにプレイヤーへの攻撃だけが
    提示される。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmbd11-d05"], "mana": ["T1090"] * 7,
               "shield": ["T001"] * 5},
              {"bz": ["T1091"], "shield": ["T001"] * 5})
    seen = {}

    def stop(e, d):
        if d["kind"] == "attack":
            keys = [o["key"] for o in d["options"]]
            if any(k.startswith("attack:dmbd11-d05")
                   for k in keys):
                seen["keys"] = keys
                return True
        return False

    _drive(e, stop)
    assert "attack:dmbd11-d05:player" in seen["keys"]
    assert not any(k.startswith("attack:dmbd11-d05:T")
                   for k in seen["keys"])


def test_d05_joe_bottom_and_draw():
    """実カード J・O・E: 5マナで召喚でき、ターンの終わりに
    山札の一番下へ置かれ、1枚引く。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmbd11-d05"], "mana": ["T1090"] * 5,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    _drive(e, lambda e, d: d["kind"] == "charge"
           and d["player"] == 1, joe=True)
    assert "dmbd11-d05" not in _defns(e, "bz", 0)
    deck = e.zlist("deck", 0)
    assert e.s.cards[deck[-1]].defn == "dmbd11-d05"
    assert len(e.zlist("hand", 0)) == 1
