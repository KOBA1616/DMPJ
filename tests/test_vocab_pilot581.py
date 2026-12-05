"""語彙パイロット第581弾: hand_summon_condition
（相手のターンの終わりに、そのターン相手がクリーチャーを
３体以上召喚していれば、このクリーチャーを手札から
バトルゾーンに出してもよい、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 手札ゾーン誘発＋ when {event: turn_end, player: opp} ＋
  may [play_free {ref: self}] は第573弾の確立形。
- 条件「そのターン相手がクリーチャーを３体以上召喚して
  いれば」は履歴式 turn_count {kind: summon, owner: opp}
  >= 3（kind: summon は reason: summon の出場だけを数える
  既存の履歴カウンタ）。
- 出た時／攻撃する時の「山札の上から１枚目を表向きにし、
  ジョーカーズ・クリーチャーなら出す、それ以外なら手札に
  加える」は choose {from_top: 1, look: true} → as 束縛 →
  op if {exists {ref, filter}} の確立形（ポッピン・マメスレー
  dm22rp2x-071／紅神龍バルガゲイザー dm23bd4-031 の登録形。
  出す側は play_free {ref: t}、手札側は move reason: draw）。
- W・ブレイカーは keyword double_breaker。
残っていた dmrp02-s01 は turn_count summon が入る前に
「手札からの条件召喚を表す語彙が無い」とされたドリフト。
- T1501 バレット型: dmrp02-s01 と同形。
踏み台: T001（相手の召喚役・盾役）/ T068（ジョーカーズの
山札役）/ T423（ゼロ文明マナ役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1501 = ("相手のターンの終わりに、そのターン相手が"
             "クリーチャーを３体以上召喚していれば、"
             "このクリーチャーを手札からバトルゾーンに"
             "出してもよい。\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "このクリーチャーがバトルゾーンに出た時または"
             "攻撃する時、自分の山札の上から１枚目を表向きに"
             "する。それがジョーカーズ・クリーチャーなら、"
             "バトルゾーンに出す。それ以外なら、手札に加える。")

_REVEAL = [
    {"op": "choose",
     "select": {"zone": "deck", "owner": "you", "from_top": 1,
                "look": True, "count": 1},
     "as": "t"},
    {"op": "if",
     "cond": {"exists": {"ref": "t",
                         "filter": {"types": ["creature"],
                                    "race_has": "ジョーカーズ"}}},
     "then": [{"op": "play_free",
               "select": {"ref": "t", "count": "all"}}],
     "else": [{"op": "move",
               "select": {"ref": "t", "count": "all"},
               "to": "hand", "reason": "draw"}]}]

FORM_1501 = {
    "id": "T1501", "name": "T1501 バレット型",
    "types": ["creature"], "civs": ["zero"], "cost": 8,
    "power": 8000, "races": ["ジョーカーズ"], "mana": 1,
    "keywords": ["double_breaker"], "text": TEXT_1501,
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "turn_end", "player": "opp"},
         "if": {"cmp": [{"turn_count": {"kind": "summon",
                                         "owner": "opp"}}, ">=", 3]},
         "effect": [
             {"op": "may",
              "body": [{"op": "play_free",
                        "select": {"ref": "self", "count": 1}}]}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": _REVEAL},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": _REVEAL}],
}


def test_pilot581_parse_and_skeleton():
    d = find(PROTO, "T1501")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1501
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _drive(e, foe_summons_left, accept=True):
    """自分のターンは素通りし、相手ターンに foe_summons 体まで
    召喚させる。相手ターン終わりの yes_no（手札誘発の may）に
    accept で応答し、自分の次の charge 決定で止める。
    戻り値: may が提示されたか。"""
    offered = {"seen": False}
    own_charges = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0:
            own_charges += 1
            if own_charges >= 2:
                return offered["seen"]
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            offered["seen"] = True
            want = "yes" if accept else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "main" and d["player"] == 1:
            plays = [k for k in keys if k.startswith("play:T001")]
            if plays and foe_summons_left[0] > 0:
                foe_summons_left[0] -= 1
                e.answer([keys.index(plays[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の charge に到達しなかった")


def _run(rules, foe_hand, accept=True):
    e = setup(rules,
              {"hand": ["T1501"], "shield": ["T001"] * 5},
              {"hand": foe_hand, "mana": ["T001"] * 6,
               "shield": ["T001"] * 5},
              filler="T068", deck_size=6, deck_left=[3, None])
    return e, _drive(e, [len(foe_hand)], accept=accept)


def test_pilot581_hand_trigger_after_three_summons(rules):
    """相手が３体召喚したターン、その終わりに手札から
    出してもよいと提示され、出ると CIP で山札の上の
    ジョーカーズ（T1501）も出る。"""
    e, offered = _run(rules, ["T001"] * 3)
    assert offered
    assert sorted(_defns(e, "bz", 0)) == ["T068", "T1501"]
    assert "T1501" not in _defns(e, "hand", 0)
    assert sorted(_defns(e, "bz", 1)) == ["T001"] * 3


def test_pilot581_no_offer_after_two_summons(rules):
    """対照: 相手の召喚が２体なら提示されず、手札に残る。"""
    e, offered = _run(rules, ["T001"] * 2)
    assert not offered
    assert "T1501" in _defns(e, "hand", 0)
    assert _defns(e, "bz", 0) == []


def test_pilot581_decline_keeps_in_hand(rules):
    """対照: ３体召喚されても may を断れば手札に残る。"""
    e, offered = _run(rules, ["T001"] * 3, accept=False)
    assert offered
    assert "T1501" in _defns(e, "hand", 0)
    assert _defns(e, "bz", 0) == []


def test_pilot581_cip_and_attack_reveal_to_hand(rules):
    """通常召喚でも CIP が働く: 山札の上がジョーカーズで
    なければ手札に加える。攻撃する時も同じ誘発が働く。"""
    e = setup(rules,
              {"hand": ["T1501"],
               "mana": ["T423"] + ["T001"] * 7,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=6, deck_left=[5, None])
    summoned = False
    attacked = False
    own_charges = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0:
            own_charges += 1
            if own_charges >= 3 and attacked:
                break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 \
                and not summoned and "play:T1501" in keys:
            e.answer([keys.index("play:T1501")])
            summoned = True
        elif d["kind"] == "attack" and d["player"] == 0 \
                and summoned and not attacked \
                and "attack:T1501:player" in keys:
            e.answer([keys.index("attack:T1501:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert summoned and attacked
    assert _defns(e, "bz", 0) == ["T1501"]
    # 手札の T001: ターン1ドロー＋CIP＋ターン2ドロー＋攻撃時誘発
    assert _defns(e, "hand", 0).count("T001") == 4
