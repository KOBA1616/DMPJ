"""語彙パイロット第577弾: destroy_self_after_attacking_player
（相手プレイヤーを攻撃したあと、持ち主の墓地に置かれる、
pure 1件）。

新語彙なし。形は正本 dmsd16-013 の登録形そのもの:
trigger {when: {event: attack_end, subject: self,
target: player}, effect: [move {ref: self} to graveyard
reason: put]}（第319弾の形A。攻撃誘発＋delayed_trigger で
組む dmpcd01-r14 の別形もあるが、本家族の対象 dm02-046 は
dmsd16-013 の同名別刷りで、正本の形に一致させる）。
対象の dm02-046 は canon_id = dmsd16-013 で、正本が
converted に登録済み（source.aliases に dm02-046 を含む）
ため、本弾は登録形の検証＋rejects 行の stale クリーン
アップが本体（ラウンド421の注記が言及する dm02-046 型
stale の実物）。
- T1497 ボーン・スライム型: dmsd16-013 と同形。
踏み台: T001（盾）/ T667（パワー500。バトル対照役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1497 = ("ブロッカー（このクリーチャーをタップして、"
             "相手クリーチャーの攻撃先をこのクリーチャーに"
             "変更してもよい）\n"
             "このクリーチャーが相手プレイヤーを攻撃する時、"
             "攻撃の後、破壊する。")

FORM_1497 = {
    "id": "T1497", "name": "T1497 ボーン・スライム型",
    "types": ["creature"], "civs": ["darkness"], "cost": 1,
    "power": 1000, "races": ["リビング・デッド"], "mana": 1,
    "keywords": ["blocker"],
    "text": TEXT_1497,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack_end", "subject": "self",
                  "target": "player"},
         "effect": [{"op": "move", "select": {"ref": "self"},
                     "to": "graveyard", "reason": "put"}]}],
}


def test_pilot577_parse_and_skeleton():
    d = find(PROTO, "T1497")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1497
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def test_pilot577_destroyed_after_attacking_player(rules):
    """プレイヤーを攻撃すると、攻撃の後に墓地に置かれる。
    相手の2回目の charge 決定時点でバトルゾーンから消え、
    墓地にある。"""
    e = setup(rules,
              {"bz": ["T1497"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    charges1 = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            if d["player"] == 1:
                charges1 += 1
                if charges1 == 2:
                    break
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            e.answer([keys.index("pass")])
        elif d["kind"] == "attack":
            if (d["player"] == 0
                    and "attack:T1497:player" in keys):
                e.answer([keys.index("attack:T1497:player")])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert _defns(e, "bz", 0) == []
    assert _defns(e, "graveyard", 0) == ["T1497"]


def test_pilot577_survives_after_attacking_creature(rules):
    """対照: クリーチャーを攻撃してバトルに勝った場合は
    墓地に置かれない（target: player の限定）。相手の
    T667（パワー500）がターン1に攻撃してタップし、
    自分のターン2に T1497 が攻撃して破壊する。"""
    e = setup(rules,
              {"bz": ["T1497"], "shield": ["T001"] * 5},
              {"bz": ["T667"], "shield": ["T001"] * 5})
    charges0 = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            if d["player"] == 0:
                charges0 += 1
                if charges0 == 3:
                    break
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            e.answer([keys.index("pass")])
        elif d["kind"] == "attack":
            if (d["player"] == 1
                    and "attack:T667:player" in keys):
                e.answer([keys.index("attack:T667:player")])
            elif (d["player"] == 0 and charges0 == 2
                    and "attack:T1497:T667" in keys):
                e.answer([keys.index("attack:T1497:T667")])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert _defns(e, "bz", 0) == ["T1497"]
    assert _defns(e, "graveyard", 0) == []
    assert _defns(e, "graveyard", 1) == ["T667"]
