"""語彙パイロット第589弾: cost_less_than_destroyed
（自分のファイアー・バードが破壊された時、それより
コストが小さいファイアー・バードを墓地から出す、
pure 1件）。

新語彙なし。部品はすべて確立済み:
- 誘発は when {event: move, from: bz, to: graveyard,
  reason: destroy, subject: {owner: you, filter:
  {types: [creature], race_has: ファイアー・バード}}}。
- 「それよりコストが小さい」は dm24ex3-rp1010 の
  確立形: 墓地からの move のフィルタに cost_le
  {sum: [{cost_of: event.subject}, -1]} を書く
  （第149弾の cost_of: event.subject の先例＋
  dmrp16-014 の -1 式）。出すのは move to bz
  reason: put（召喚ではない）＋ may。
残っていた dm24ex1-031 は「破壊されたカードのコストと
比較する条件を表す語彙が無い」とされたドリフトで、
event.subject の cost_of を式で参照できるようになった
ことで正確に表せる。革命チェンジは partial 構築済み
（declare＋swap）。
- T1509 マーチ・ルピア型: dm24ex1-031 と同形。
踏み台: T650（ファイアー・バード・コスト3）/
T624（ファイアー・バード・コスト2・能力なし）/
T1507（第587弾の破壊呪文。ミルは filler の T142・
コスト7で固定）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1509 = ("革命チェンジ：コスト３以上のファイアー・バード\n"
             "スピードアタッカー\n"
             "スレイヤー　W・ブレイカー\n"
             "自分のファイアー・バード・クリーチャーが破壊された時、"
             "それよりコストが小さいファイアー・バード・"
             "クリーチャーを１体、自分の墓地から出してもよい。")

FORM_1509 = {
    "id": "T1509", "name": "T1509 マーチ・ルピア型",
    "types": ["creature"], "civs": ["darkness", "fire"], "cost": 6,
    "power": 6000, "races": ["アーマード・ドラゴン", "ファイアー・バード"],
    "mana": 1,
    "keywords": ["speed_attacker", "slayer", "double_breaker"],
    "text": TEXT_1509,
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"cost_ge": 3,
                                         "race_has": "ファイアー・バード"}}},
         "effect": [
             {"op": "swap",
              "out": {"ref": "event.subject"},
              "in": {"ref": "self"}}]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "race_has": "ファイアー・バード"}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "graveyard", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "race_has": "ファイアー・バード",
                                        "cost_le": {"sum": [
                                            {"cost_of": "event.subject"},
                                            -1]}},
                             "count": 1},
                  "to": "bz", "reason": "put"}]}]}],
}


def test_pilot589_parse_and_skeleton():
    d = find(PROTO, "T1509")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1509
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_opp_cast(e, pick=None, accept=True):
    """相手（player 1）が main で T1507 を唱え、
    次の自分の charge 決定まで進める。player 0 の
    yes_no（マーチ型の may）には accept で答える。"""
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0 and played:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 1 and not played \
                and "play:T1507" in keys:
            e.answer([keys.index("play:T1507")])
            played = True
        elif pick is not None and any(pick in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if pick in k)])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            want = "yes" if accept else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def _opp_setup(p0):
    return (p0,
            {"hand": ["T1507"],
             "mana": ["T1507", "T1507", "T1507", "T1507"],
             "shield": ["T001"] * 5})


def test_pilot589_put_smaller_when_ally_destroyed(rules):
    """自分の T650（コスト3）が破壊されると、それより
    小さい T624（コスト2）を墓地から出せる。"""
    p0, p1 = _opp_setup(
        {"bz": ["T1509", "T650"], "graveyard": ["T624"],
         "shield": ["T001"] * 5})
    e = setup(rules, p0, p1, filler="T142", deck_size=20)
    _drive_opp_cast(e, pick="T650")
    assert _defns(e, "bz", 0) == ["T1509", "T624"]
    assert _defns(e, "graveyard", 0) == ["T650"]


def test_pilot589_put_smaller_when_self_destroyed(rules):
    """T1509 自身（コスト6）が破壊された時も誘発し、
    T624（コスト2）を墓地から出せる（自分自身は
    コスト6で候補にならない）。"""
    p0, p1 = _opp_setup(
        {"bz": ["T1509"], "graveyard": ["T624"],
         "shield": ["T001"] * 5})
    e = setup(rules, p0, p1, filler="T142", deck_size=20)
    _drive_opp_cast(e)
    assert _defns(e, "bz", 0) == ["T624"]
    assert _defns(e, "graveyard", 0) == ["T1509"]


def test_pilot589_no_put_without_smaller(rules):
    """対照: 墓地のファイアー・バードが破壊された
    T650 と同じコスト3では「より小さい」を満たさず
    出ない。"""
    p0, p1 = _opp_setup(
        {"bz": ["T1509", "T650"], "graveyard": ["T650"],
         "shield": ["T001"] * 5})
    e = setup(rules, p0, p1, filler="T142", deck_size=20)
    _drive_opp_cast(e, pick="T650")
    assert _defns(e, "bz", 0) == ["T1509"]
    assert _defns(e, "graveyard", 0) == ["T650", "T650"]


def test_pilot589_decline_put(rules):
    """対照: may を断れば墓地から出ない。"""
    p0, p1 = _opp_setup(
        {"bz": ["T1509", "T650"], "graveyard": ["T624"],
         "shield": ["T001"] * 5})
    e = setup(rules, p0, p1, filler="T142", deck_size=20)
    _drive_opp_cast(e, pick="T650", accept=False)
    assert _defns(e, "bz", 0) == ["T1509"]
    assert _defns(e, "graveyard", 0) == ["T624", "T650"]
