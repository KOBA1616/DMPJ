"""語彙パイロット第567弾の実カード parse テスト（ラウンド601で登録）。

summon_from_mana_once 家族1件:
- dm24ex3-037 ルナコバルト アサギ（出た時: 山札の上2枚を見て
  1枚をマナゾーン、もう1枚を手札に。自分のターンに一度、
  超化獣クリーチャーを1体、自分のマナゾーンから召喚してもよい）
実挙動は full_rules で実カード自身を固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

TEXT = ("このクリーチャーが出た時、自分の山札の上から２枚を見る。"
        "そのうちの１枚をマナゾーンに置き、もう１枚を手札に加える。\n"
        "自分のターンに一度、超化獣クリーチャーを１体、"
        "自分のマナゾーンから召喚してもよい。")

FORM = {
    "id": "dm24ex3-037", "name": "ルナコバルト アサギ",
    "types": ["creature"], "civs": ["nature"], "cost": 4, "power": 3000,
    "races": ["ジャイアント・スノーフェアリー"], "mana": 1,
    "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 2,
                         "look": True, "count": "all"},
              "as": "a"},
             {"op": "move",
              "select": {"ref": "a", "count": 1},
              "to": "mana", "reason": "put"},
             {"op": "move",
              "select": {"ref": "a", "count": "all"},
              "to": "hand", "reason": "draw"}]},
        {"kind": "static",
         "if": {"is_turn": "you"},
         "affects": {"filter": {"types": ["creature"],
                                "race_has": "超化獣"},
                     "owner": "you", "zone": "mana"},
         "mod": {"allow": [{"action": "summon_from_mana",
                            "once": True}]}}],
}


def test_asagi_registered_form():
    d = find(CONV, "dm24ex3-037")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dm24rp2-025", "promoy23-032"]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _play_and_settle(e, play_key, done, max_steps=300):
    played = False
    for _ in range(max_steps):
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


def test_asagi_cip_split_look_two():
    """実カードの出た時: 2枚見て1枚をマナ、1枚を手札に加える。"""
    e = setup(full_rules(),
              {"hand": ["dm24ex3-037"], "mana": ["T001"] * 4,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    assert _play_and_settle(
        e, "play:dm24ex3-037",
        lambda e: "dm24ex3-037" in _defns(e, "bz", 0)
        and len(e.zlist("hand", 0)) == 1)
    assert len(e.zlist("mana", 0)) == 5
    assert len(e.zlist("deck", 0)) == 18


def test_asagi_mana_summon_real_hyper_beast():
    """実カードが場にいれば、マナゾーンの超化獣（実カード
    dm24rp2-049 森翠月 ダイダイ）を召喚できる。"""
    e = setup(full_rules(),
              {"bz": ["dm24ex3-037"],
               "mana": ["dm24rp2-049", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    for _ in range(80):
        d = e.advance()
        assert d is not None, "game ended"
        if d["kind"] == "main":
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    keys = [o["key"] for o in d["options"]]
    assert "play:dm24rp2-049:msum" in keys
    assert _play_and_settle(
        e, "play:dm24rp2-049:msum",
        lambda e: "dm24rp2-049" in _defns(e, "bz", 0))
