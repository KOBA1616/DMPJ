"""語彙パイロット第564弾の実カード parse テスト（ラウンド598で登録）。

draw_until_equal 家族1件:
- dm24bd6-005 シダン教皇 バラモン / 「我が言葉のみを信じるのだ！」
  （ツインパクト。クリーチャー面: ブロッカー＋出た時、相手の手札が
  自分より多ければ同じ枚数になるまで引く。呪文面: S・トリガー、
  相手のマナが自分より多ければ山札の上２枚を裏向きのままマナへ）
実挙動は full_rules で実カード自身の両面を固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

TEXT = ("シダン教皇 バラモン： ブロッカー\n"
        "このクリーチャーが出た時、相手の手札が自分のより多ければ、"
        "同じ枚数になるまでカードを引く。"
        "／「我が言葉のみを信じるのだ！」： S・トリガー\n"
        "相手のマナゾーンにあるカードが自分のより多ければ、"
        "自分の山札の上から２枚を裏向きのままマナゾーンに置く。")

_DIFF_DRAW = {"sum": [{"count": {"zone": "hand", "owner": "opp"}},
                      {"mul": [-1, {"count": {"zone": "hand",
                                              "owner": "you"}}]}]}

FORM = {
    "id": "dm24bd6-005",
    "name": "シダン教皇 バラモン / 「我が言葉のみを信じるのだ！」",
    "faces": [
        {"name": "シダン教皇 バラモン",
         "types": ["creature"], "civs": ["light"], "cost": 6, "power": 5500,
         "races": ["オラクル・セレス"], "mana": 1,
         "keywords": ["blocker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": [
                  {"op": "if",
                   "cond": {"cmp": [{"count": {"zone": "hand",
                                               "owner": "opp"}},
                                    ">",
                                    {"count": {"zone": "hand",
                                               "owner": "you"}}]},
                   "then": [{"op": "draw", "count": _DIFF_DRAW}]}]}]},
        {"name": "「我が言葉のみを信じるのだ！」",
         "types": ["spell"], "civs": ["light"], "cost": 4, "mana": 1,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "if",
              "cond": {"cmp": [{"count": {"zone": "mana", "owner": "opp"}},
                               ">",
                               {"count": {"zone": "mana",
                                          "owner": "you"}}]},
              "then": [{"op": "move",
                        "select": {"zone": "deck", "owner": "you",
                                   "from_top": 2},
                        "to": "mana", "reason": "put",
                        "face_down": True}]}]},
    ],
    "text": TEXT,
}


def test_baramon_registered_form():
    d = find(CONV, "dm24bd6-005")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert "aliases" not in d["source"]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _play_and_settle(e, play_key, done):
    played = False
    for _ in range(300):
        if played and done(e):
            return played
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and not played and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return played


def test_baramon_cip_draws_until_equal():
    """実カード バラモン: 相手の手札4枚 > 自分0枚（召喚後）で
    ちょうど4枚引く。"""
    e = setup(full_rules(),
              {"hand": ["dm24bd6-005"], "mana": ["T1477"] * 6,
               "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    assert _play_and_settle(e, "play:dm24bd6-005:0",
                            lambda e: "dm24bd6-005" in _defns(e, "bz", 0))
    assert len(e.zlist("hand", 0)) == 4
    assert len(e.zlist("deck", 0)) == 16


def test_baramon_spell_puts_two_face_down_mana():
    """実カードの呪文面: 相手のマナ6枚 > 自分4枚で、山札の上2枚が
    裏向きのままマナゾーンに置かれる。"""
    e = setup(full_rules(),
              {"hand": ["dm24bd6-005"], "mana": ["T1477"] * 4,
               "shield": ["T001"] * 5},
              {"mana": ["T001"] * 6, "shield": ["T001"] * 5})
    assert _play_and_settle(
        e, "play:dm24bd6-005:1",
        lambda e: "dm24bd6-005" in _defns(e, "graveyard", 0))
    mana = e.zlist("mana", 0)
    assert len(mana) == 6
    assert sum(1 for c in mana if e.s.cards[c].face_down) == 2
    assert len(e.zlist("deck", 0)) == 18
