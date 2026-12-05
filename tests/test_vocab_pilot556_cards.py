"""語彙パイロット第556弾の実カード parse テスト（ラウンド590で登録）。

turn_destroyed_count 家族:
- dm26rp2-std008 《禁断竜王 Vol-Val-8》: EXライフ／スピードアタッカー
  （partial のキーワード変換済み）＋ジャストダイバー（出た時の
  modify deny の確立形）＋ T・ブレイカー（triple_breaker）＋
  攻撃誘発「上から５枚を見て２枚まで手札に加え、残りを好きな順序で
  山札の下に置く。その後、パワー6000以下のクリーチャーをすべて
  破壊してもよい」（choose look → move hand → move deck →
  may destroy all の確立形）＋「自分のターンの終わりに、このターン、
  クリーチャーが４体以上破壊されていれば追加ターン」（turn_count
  {kind: destroyed, owner: any} >= 4 ＋ op extra_turn）。
実挙動は proto の小型役（T001/T007）で固定する。T007 の身代わり
置換は decline して破壊を通す。
"""
import os
from collections import Counter
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_008 = {
    "id": "dm26rp2-std008",
    "name": "禁断竜王 Vol-Val-8",
    "types": ["creature"],
    "civs": ["water", "fire", "nature"], "cost": 9, "power": 54321,
    "races": ["ディスペクター", "アーマード・ドラゴン", "アース・ドラゴン",
              "禁断"],
    "mana": 1,
    "keywords": ["ex_life", "speed_attacker", "triple_breaker"],
    "text": ("EXライフ\n"
             "スピードアタッカー\n"
             "ジャストダイバーT・ブレイカー\n"
             "このクリーチャーが攻撃する時、自分の山札の上から５枚を見て、その中から２枚まで手札に加える。残りを好きな順序で山札の下に置く。その後、パワー6000以下のクリーチャーをすべて破壊してもよい。\n"
             "自分のターンの終わりに、このターン、クリーチャーが４体以上破壊されていれば、このターンの後に自分のターンを追加する。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"deny": ["be_chosen", "be_attacked"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 5,
                         "look": True, "count": "all"},
              "as": "pile"},
             {"op": "move",
              "select": {"ref": "pile", "count": 2, "up_to": True},
              "to": "hand", "reason": "draw"},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "deck", "reason": "put"},
             {"op": "may",
              "body": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "any",
                              "filter": {"types": ["creature"],
                                         "power_le": 6000},
                              "count": "all"}}]}]},
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"cmp": [{"turn_count": {"kind": "destroyed",
                                        "owner": "any"}}, ">=", 4]},
         "effect": [{"op": "extra_turn"}]}],
}


def test_008_parse_and_skeleton():
    d = find(CONV, "dm26rp2-std008")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_008
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _drive(e, *, destroy_yes=True):
    """実カードで1回攻撃し、最初の charge 決定まで進める。"""
    first_charge = None
    may_log = []
    state = {"attacked": False, "choose_seen": 0}
    for _ in range(1200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            first_charge = d["player"]
            break
        elif d["kind"] == "attack":
            if not state["attacked"] and "attack:dm26rp2-std008:player" in keys:
                state["attacked"] = True
                e.answer([keys.index("attack:dm26rp2-std008:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            state["choose_seen"] += 1
            if state["choose_seen"] == 1:
                e.answer(list(range(min(2, len(keys)))))
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_replacement":
            e.answer([keys.index("decline")])
        elif d["kind"] == "yes_no":
            may_log.append(d)
            e.answer([keys.index("yes" if destroy_yes else "no")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return first_charge, may_log


def test_008_real_card_attack_and_extra_turn():
    """実カード: 攻撃で上5枚から2枚を手札に加え、自他の小型4体を
    破壊すると、ターン終わりに追加ターンが入る。"""
    e = scenario.build(full_rules(), {
        "p0": {"bz": ["dm26rp2-std008", "T001", "T007"],
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"bz": ["T001", "T007"],
               "shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": 590})
    first_charge, may_log = _drive(e, destroy_yes=True)
    assert len(may_log) == 1
    # 手札 = 攻撃誘発で加えた2枚＋追加ターンの開始時ドロー1枚
    # （ドローは charge 決定の提示より前に解決される）
    assert len(e.zlist("hand", 0)) == 3
    assert len(e.zlist("deck", 0)) == 37   # 40 - 2（手札へ）- 1（ドロー）
    assert _defns(e, "graveyard", 0).get("T001", 0) == 1
    assert _defns(e, "graveyard", 0).get("T007", 0) == 1
    assert _defns(e, "graveyard", 1).get("T001", 0) == 1
    assert _defns(e, "graveyard", 1).get("T007", 0) == 1
    assert _defns(e, "bz", 0).get("dm26rp2-std008", 0) == 1
    assert first_charge == 0   # 追加ターン: 次の charge も自分
