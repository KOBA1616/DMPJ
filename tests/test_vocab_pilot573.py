"""語彙パイロット第573弾: destroyed_this_turn_condition
（相手のターンの終わりに、そのターン自分のクリーチャーが
破壊されていて、自分のマナゾーンに闇と火文明があれば、
手札からコストを支払わずに唱えてもよい、pure 1件）。

新規語彙は足さない:
- 「そのターン自分のクリーチャーが破壊されていて」は履歴式
  turn_count {kind: destroyed, owner: you} >= 1（第556弾で
  kind: destroyed の確立。記録は bz から墓地へ reason: destroy
  で離れた数）。
- 手札ゾーン誘発＋ may [play_free {ref: self}] は第515弾の
  確立形。誘発点は when {event: turn_end, player: opp}。
- マナの文明条件は exists {zone: mana, owner: you,
  filter: {civs: [...]}} を2つ（第515弾の確立形）。
- 呪文本体: destroy {select: {zone: bz, owner: opp, ...}} と、
  may の中の全手札 discard（choose count: all → move
  reason: discard、第553弾の確立形）＋ draw 3。
残っていた dm26ex2-mc012 は turn_count destroyed が入る前に
「破壊されたターンの条件を表す語彙が無い」とされたドリフト。
- T1492 ちくしょお型: dm26ex2-mc012 と同形。
踏み台: T001（自分の小型・手札・山札）/ T142（相手の巨獣）/
T1445（闇マナ役）/ T1442（火マナ役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1492 = ("相手のターンの終わりに、そのターン自分のクリーチャーが"
             "破壊されていて、自分のマナゾーンに闇と火文明があれば、"
             "この呪文をコストを支払わずに唱えてもよい。\n"
             "相手のクリーチャーを１体選び、破壊する。\n"
             "自分の手札をすべて捨ててもよい。そうしたら、"
             "カードを３枚引く。")

FORM_1492 = {
    "id": "T1492", "name": "T1492 ちくしょお型",
    "types": ["spell"], "civs": ["darkness", "fire"], "cost": 6,
    "mana": 1, "text": TEXT_1492,
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "turn_end", "player": "opp"},
         "if": {"all": [
             {"cmp": [{"turn_count": {"kind": "destroyed",
                                       "owner": "you"}}, ">=", 1]},
             {"exists": {"zone": "mana", "owner": "you",
                         "filter": {"civs": ["darkness"]}}},
             {"exists": {"zone": "mana", "owner": "you",
                         "filter": {"civs": ["fire"]}}}]},
         "effect": [
             {"op": "may",
              "body": [{"op": "play_free",
                        "select": {"ref": "self", "count": 1}}]}]}],
    "spell": [
        {"op": "destroy",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "may",
         "body": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "count": "all"},
              "as": "d"},
             {"op": "move",
              "select": {"ref": "d", "count": "all"},
              "to": "graveyard", "reason": "discard"},
             {"op": "draw", "count": 3}]}],
}


def test_pilot573_parse_and_skeleton():
    d = find(PROTO, "T1492")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1492
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, foe_attacks):
    """自分の T001 で攻撃（タップ）→ 相手ターンに T142 の攻撃を
    受ける／受けない → 相手ターン終わりの誘発に応答し、
    自分の次の charge 決定まで進める。"""
    attacked = False
    foe_attacked = False
    cast_answered = False
    discard_answered = False
    own_charges = 0
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 0:
            own_charges += 1
            if own_charges >= 2:
                return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked and "attack:T001:player" in keys:
            e.answer([keys.index("attack:T001:player")])
            attacked = True
        elif d["kind"] == "attack" and d["player"] == 1 \
                and foe_attacks and not foe_attacked \
                and "attack:T142:T001" in keys:
            e.answer([keys.index("attack:T142:T001")])
            foe_attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no" and d["player"] == 0 \
                and foe_attacked and not cast_answered:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
            cast_answered = True
        elif d["kind"] == "yes_no" and d["player"] == 0 \
                and cast_answered and not discard_answered:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
            discard_answered = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の charge に到達しなかった")


def _base(mana):
    return ({"hand": ["T1492", "T001", "T001"], "bz": ["T001"],
             "mana": mana, "shield": ["T001"] * 5},
            {"bz": ["T142"], "shield": ["T001"] * 5})


def test_pilot573_cast_at_opp_turn_end_after_own_creature_destroyed(rules):
    """相手ターンに自分のクリーチャーが破壊され、闇＋火マナが
    あれば、相手ターン終わりに手札から無料で唱えられる:
    相手の T142 を破壊し、手札をすべて捨てて3枚引く。"""
    p0, p1 = _base(["T1445", "T1442", "T001", "T001"])
    e = setup(rules, p0, p1)
    _drive(e, foe_attacks=True)
    assert _defns(e, "graveyard", 1) == ["T142"]
    assert sorted(_defns(e, "graveyard", 0)) == \
        ["T001", "T001", "T001", "T1492"]
    assert "T1492" not in _defns(e, "hand", 0)
    assert len(e.zlist("hand", 0)) >= 3


def test_pilot573_no_cast_without_destruction(rules):
    """対照: 相手が攻撃してこなければ（破壊なし）提示されない。"""
    p0, p1 = _base(["T1445", "T1442", "T001", "T001"])
    e = setup(rules, p0, p1)
    _drive(e, foe_attacks=False)
    assert "T1492" in _defns(e, "hand", 0)
    assert "T001" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 1) == []


def test_pilot573_no_cast_without_fire_mana(rules):
    """対照: 破壊されても火マナが無ければ提示されない。"""
    p0, p1 = _base(["T1445", "T001", "T001", "T001"])
    e = setup(rules, p0, p1)
    _drive(e, foe_attacks=True)
    assert "T1492" in _defns(e, "hand", 0)
    assert _defns(e, "graveyard", 1) == []
    assert "T001" in _defns(e, "graveyard", 0)
