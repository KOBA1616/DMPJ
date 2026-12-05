"""語彙パイロット第564弾: draw_until_equal（相手と同じ枚数になるまで引く、pure 1件）。

新規語彙は足さない: 「同じ枚数になるまで引く」は第559弾で確立した
差分式ドロー {sum: [相手の手札数, {mul: [-1, 自分の手札数]}]} で
表せる（第559弾は固定値5との差分だったが、基準側も count 式で
よい）。条件「相手のほうが多ければ」は op if の cmp。
残っていた dm24bd6-005 バラモンはツインパクトで、呪文面
（相手のマナが多い時、山札の上2枚を裏向きにマナへ）も
op if＋move face_down の既存形（dm24sp2-009 と同文面）で足り、
gap は split が差分式を組まなかっただけのドリフトだった。
- T1480 バラモン型: dm24bd6-005 と同形（ツインパクト）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1480 = ("シダン教皇 バラモン： ブロッカー\n"
             "このクリーチャーが出た時、相手の手札が自分のより多ければ、"
             "同じ枚数になるまでカードを引く。"
             "／「我が言葉のみを信じるのだ！」： S・トリガー\n"
             "相手のマナゾーンにあるカードが自分のより多ければ、"
             "自分の山札の上から２枚を裏向きのままマナゾーンに置く。")

_DIFF_DRAW = {"sum": [{"count": {"zone": "hand", "owner": "opp"}},
                      {"mul": [-1, {"count": {"zone": "hand",
                                              "owner": "you"}}]}]}

FORM_1480 = {
    "id": "T1480", "name": "T1480 バラモン型",
    "text": TEXT_1480,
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
}


def test_pilot564_parse_and_skeleton():
    d = find(PROTO, "T1480")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1480
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _play_and_settle(e, play_key, done):
    """play_key をプレイし、done(e) が真になったら（解決直後）止める。"""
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


def test_pilot564_cip_draws_until_equal(rules):
    """相手の手札4枚 > 自分0枚（召喚後）なら、4枚引いて同数になる。"""
    e = setup(rules,
              {"hand": ["T1480"], "mana": ["T1477"] * 6,
               "shield": ["T001"] * 5},
              {"hand": ["T001"] * 4, "shield": ["T001"] * 5})
    assert _play_and_settle(e, "play:T1480:0",
                            lambda e: "T1480" in _defns(e, "bz", 0))
    # 解決時点の相手の手札は4枚で、ちょうど4枚引いて同数になった
    # （測定時点の相手の手札5枚は、相手のターン開始ドロー込み）。
    assert len(e.zlist("hand", 0)) == 4
    assert len(e.zlist("hand", 1)) == 5
    assert len(e.zlist("deck", 0)) == 16


def test_pilot564_cip_no_draw_when_not_behind(rules):
    """対照: 自分の手札が多い時は引かない。"""
    e = setup(rules,
              {"hand": ["T1480", "T001", "T001", "T001"],
               "mana": ["T1477"] * 6, "shield": ["T001"] * 5},
              {"hand": ["T001"] * 2, "shield": ["T001"] * 5})
    assert _play_and_settle(e, "play:T1480:0",
                            lambda e: "T1480" in _defns(e, "bz", 0))
    assert len(e.zlist("hand", 0)) == 3
    assert len(e.zlist("deck", 0)) == 20


def test_pilot564_spell_puts_two_face_down_mana(rules):
    """呪文面: 相手のマナ6枚 > 自分4枚なら、山札の上2枚が
    裏向きのまま自分のマナゾーンに置かれる。"""
    e = setup(rules,
              {"hand": ["T1480"], "mana": ["T1477"] * 4,
               "shield": ["T001"] * 5},
              {"mana": ["T001"] * 6, "shield": ["T001"] * 5})
    assert _play_and_settle(e, "play:T1480:1",
                            lambda e: "T1480" in _defns(e, "graveyard", 0))
    mana = e.zlist("mana", 0)
    assert len(mana) == 6
    assert sum(1 for c in mana if e.s.cards[c].face_down) == 2
    assert len(e.zlist("deck", 0)) == 18


def test_pilot564_spell_no_put_when_not_behind(rules):
    """対照: 相手のマナが少ない時は置かない。"""
    e = setup(rules,
              {"hand": ["T1480"], "mana": ["T1477"] * 4,
               "shield": ["T001"] * 5},
              {"mana": ["T001"] * 3, "shield": ["T001"] * 5})
    assert _play_and_settle(e, "play:T1480:1",
                            lambda e: "T1480" in _defns(e, "graveyard", 0))
    assert len(e.zlist("mana", 0)) == 4
    assert len(e.zlist("deck", 0)) == 20
