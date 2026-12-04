"""語彙パイロット第579弾: entered_turn_attack
（このクリーチャーは、バトルゾーンに出たターン、相手
プレイヤーを攻撃できる、pure 1件）。

新語彙なし。第261弾の mod player_rush の self 形
（登録済み promoy17-sp4d01 と同一文面・同形:
static {affects: self, if: {exists: {ref: self,
filter: {entered_this_turn: true}}},
mod: {player_rush: true}}）で表せる。
第407弾時点の見送り理由「J・O・E と攻撃時バトル条項が
partial に未構築」は、その後の split で partial に
両条項が構築されたため解消している:
- J・O・E 2 = static {affects: self, zone: hand,
  mod: {opt_reduce: {amount: 2,
  then: deck_bottom_draw}}}（partial 構築済み）。
- 攻撃時バトル = trigger {when: {event: attack,
  subject: self}} の may + force_battle
  {a: {ref: self}, b: {zone: bz, owner: opp,
  filter: {types: [creature]}, count: 1}}
  （dm24bd1-002 の登録形と同型。partial 構築済み）。
- W・ブレイカー = keyword double_breaker
  （known キーワード）。
- T1499 バーバーパパ型: dmbd11-d05 と同形。
踏み台: T1090（火マナ役）/ T1091（標的役）/
T001（通常クリーチャー役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1499 = ("Ｊ・Ｏ・Ｅ ２ (このクリーチャーを、コストを２少なくして"
             "召喚してもよい。そうしたら、このターンの終わりに、"
             "これを自分の山札の一番下に置く。下に置いたら、"
             "カードを１枚引く)\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "このクリーチャーは、バトルゾーンに出たターン、"
             "相手プレイヤーを攻撃できる。\n"
             "このクリーチャーが攻撃する時、相手のクリーチャーを"
             "１体選んでもよい。その選んだクリーチャーと"
             "このクリーチャーをバトルさせる。")

FORM_1499 = {
    "id": "T1499", "name": "T1499 バーバーパパ型",
    "types": ["creature"], "civs": ["fire"], "cost": 7,
    "power": 7000, "races": ["ジョーカーズ"], "mana": 1,
    "keywords": ["double_breaker"],
    "text": TEXT_1499,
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


def test_pilot579_parse_and_skeleton():
    d = find(PROTO, "T1499")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1499
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, stop, joe=False, play=("T1499",)):
    """stop(e, d) が True になる決定の直前まで進める。
    joe=True なら opt_reduce の諮問に yes で答える。"""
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
                        if any(k == f"play:{t}" for t in play)),
                       None)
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


def test_pilot579_player_rush_on_entry_turn(rules):
    """出たターンに、プレイヤーへの攻撃だけが提示される
    （クリーチャーへの攻撃は提示されない）。"""
    e = setup(rules,
              {"hand": ["T1499"], "mana": ["T1090"] * 7,
               "shield": ["T001"] * 5},
              {"bz": ["T1091"], "shield": ["T001"] * 5})
    seen = {}

    def stop(e, d):
        if d["kind"] == "attack":
            keys = [o["key"] for o in d["options"]]
            if any(k.startswith("attack:T1499") for k in keys):
                seen["keys"] = keys
                return True
        return False

    _drive(e, stop)
    assert "attack:T1499:player" in seen["keys"]
    assert not any(k.startswith("attack:T1499:T")
                   for k in seen["keys"])


def test_pilot579_vanilla_no_rush_on_entry_turn(rules):
    """対照: 通常のクリーチャーは出たターンにプレイヤーを
    攻撃できない（自分のターン全体で提示されない）。"""
    e = setup(rules,
              {"hand": ["T001"], "mana": ["T001"] * 2,
               "shield": ["T001"] * 5},
              {"bz": ["T1091"], "shield": ["T001"] * 5})
    seen = {"offered": False}

    def watch(e, d):
        keys = [o["key"] for o in d["options"]]
        if "attack:T001:player" in keys:
            seen["offered"] = True
        return d["kind"] == "charge" and d["player"] == 1

    _drive(e, watch, play=("T001",))
    assert not seen["offered"]


def test_pilot579_joe_bottom_and_draw(rules):
    """J・O・E: 5マナで召喚でき、ターンの終わりに山札の
    一番下へ置かれ、1枚引く。"""
    e = setup(rules,
              {"hand": ["T1499"], "mana": ["T1090"] * 5,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    _drive(e, lambda e, d: d["kind"] == "charge"
           and d["player"] == 1, joe=True)
    assert "T1499" not in _defns(e, "bz", 0)
    deck = e.zlist("deck", 0)
    assert e.s.cards[deck[-1]].defn == "T1499"   # 山札の一番下
    assert len(e.zlist("hand", 0)) == 1           # 置いたら1ドロー


def test_pilot579_force_battle_on_attack(rules):
    """攻撃時: may で相手クリーチャーとバトルさせる。
    バトルした相手クリーチャー（パワー2000）は破壊され、
    T1499 は場に残る。"""
    e = setup(rules,
              {"bz": ["T1499"], "shield": ["T001"] * 5},
              {"bz": ["T001", "T1091"], "shield": ["T001"] * 5})
    state = {"attacked": False}

    def stop(e, d):
        return d["kind"] == "charge" and d["player"] == 1

    for _ in range(600):
        d = e.advance()
        assert d is not None
        if stop(e, d):
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and "attack:T1499:player" in keys:
            state["attacked"] = True
            e.answer([keys.index("attack:T1499:player")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "charge":
            e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手のターンに到達しなかった")
    assert state["attacked"]
    assert _defns(e, "bz", 0) == ["T1499"]
    # バトルで相手の1体が墓地へ、もう1体は場に残る
    assert len(_defns(e, "graveyard", 1)) == 1
    assert len(_defns(e, "bz", 1)) == 1
