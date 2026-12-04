"""語彙パイロット第567弾: summon_from_mana_once（自分のターンに
一度、超化獣をマナゾーンから召喚してもよい、pure 1件）。

新規語彙は足さない: partial の注記の障害（ターン1回の消費を
エンジンが追跡しない）は第510弾で解消済みで、許可は
static {if: {is_turn: you},
affects: {filter: {types: [creature], race_has: 超化獣},
owner: you, zone: mana},
mod: {allow: [{action: summon_from_mana, once: true}]}}
の確立形で表せる（第50弾の許可形＋第510弾の once 消費追跡＋
常在型 if）。残っていた dm24ex3-037 アサギの gap は drift。
- T1484 アサギ型: dm24ex3-037 と同形。
- T1485 超化獣役: マナゾーンから召喚する対象役。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1484 = ("このクリーチャーが出た時、自分の山札の上から２枚を見る。"
             "そのうちの１枚をマナゾーンに置き、もう１枚を手札に加える。\n"
             "自分のターンに一度、超化獣クリーチャーを１体、"
             "自分のマナゾーンから召喚してもよい。")

FORM_1484 = {
    "id": "T1484", "name": "T1484 アサギ型",
    "types": ["creature"], "civs": ["nature"], "cost": 4, "power": 3000,
    "races": ["ジャイアント・スノーフェアリー"], "mana": 1,
    "text": TEXT_1484,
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


def test_pilot567_parse_and_skeleton():
    d = find(PROTO, "T1484")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1484
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _main_decision(e, max_steps=80):
    """メインステップの決定まで進め、その決定を返す。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended"
        if d["kind"] == "main":
            return d
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("main step not reached")


def _play_and_settle(e, play_key, done, max_steps=300):
    """play_key をプレイし、done(e) が真になったら止める。"""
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


def test_pilot567_cip_split_look_two(rules):
    """出た時: 山札の上2枚を見て、1枚をマナゾーンに置き、
    もう1枚を手札に加える。"""
    e = setup(rules,
              {"hand": ["T1484"], "mana": ["T001"] * 4,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    assert _play_and_settle(e, "play:T1484",
                            lambda e: "T1484" in _defns(e, "bz", 0)
                            and len(e.zlist("hand", 0)) == 1)
    assert len(e.zlist("mana", 0)) == 5
    assert len(e.zlist("deck", 0)) == 18


def test_pilot567_mana_summon_hyper_beast(rules):
    """アサギ型が場にいれば、マナゾーンの超化獣を
    コストを支払って召喚できる。"""
    e = setup(rules,
              {"bz": ["T1484"],
               "mana": ["T1485", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    d = _main_decision(e)
    keys = [o["key"] for o in d["options"]]
    assert "play:T1485:msum" in keys
    assert _play_and_settle(e, "play:T1485:msum",
                            lambda e: "T1485" in _defns(e, "bz", 0))
    tapped = sum(1 for c in e.zlist("mana", 0) if e.s.cards[c].tapped)
    assert tapped == 3


def test_pilot567_mana_summon_once_per_turn(rules):
    """許可は自分のターンに一度だけ: 使った後は、残りの
    超化獣にもマナ召喚の選択肢が出ない（選択肢の再計算で
    確認する。第510弾の教訓どおり、次のメイン決定まで
    進めると次のターンになってしまう）。"""
    e = setup(rules,
              {"bz": ["T1484"],
               "mana": ["T1485", "T1485"] + ["T001"] * 6,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    d = _main_decision(e)
    keys = [o["key"] for o in d["options"]]
    assert "play:T1485:msum" in keys
    e.answer([keys.index("play:T1485:msum")])
    for _ in range(200):
        if "T1485" in _defns(e, "bz", 0):
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1485" in _defns(e, "bz", 0)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1485:msum" not in keys


def test_pilot567_mana_summon_filter(rules):
    """対照: 超化獣でないクリーチャー（T001、種族 テスト）には
    マナ召喚の選択肢が出ない。"""
    e = setup(rules,
              {"bz": ["T1484"], "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    d = _main_decision(e)
    keys = [o["key"] for o in d["options"]]
    assert "play:T001:msum" not in keys
