"""語彙パイロット第556弾: turn_destroyed_count
（そのターンに破壊されたクリーチャー数の条件）＋追加ターン。

《禁断竜王 Vol-Val-8》dm26rp2-std008 型:
「自分のターンの終わりに、このターン、クリーチャーが４体以上破壊
されていれば、このターンの後に自分のターンを追加する。」
- 「４体以上破壊されていれば」: 履歴式 turn_count {kind: destroyed,
  owner: any} >= 4（destroyed は bz から墓地へ reason: destroy で
  離れた数を両プレイヤー分で数える。dmrp09-044 等の登録先例あり）
- 「自分のターンを追加する」: op extra_turn（登録先例あり）
- 攻撃誘発の「上から５枚を見て２枚まで手札に加え、残りを好きな
  順序で山札の下に置く」: choose {from_top: 5, look: true,
  count: all} as pile → move {ref: pile, count: 2, up_to: true}
  to: hand reason: draw → move {ref: pile, count: all} to: deck
  reason: put（dm23bd1-006／dm24bd4-008 の確立形）
- 「パワー6000以下のクリーチャーをすべて破壊してもよい」:
  may ＋ destroy {select: {zone: bz, owner: any, filter:
  {types: [creature], power_le: 6000}, count: all}}
- ジャストダイバー: 出た時の modify {deny: [be_chosen, be_attacked]}
  duration: until_next_own_turn_start（登録先例の確立形）
本弾は新規語彙なし・エンジン変更なしの drift 解消。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find as _find_in  # noqa: E402

TABLES = load_tables()

FORM_T1466 = {
    "id": "T1466", "name": "T1466 Vol-Val-8型",
    "types": ["creature"],
    "civs": ["water", "fire", "nature"], "cost": 9, "power": 54321,
    "races": ["ディスペクター", "アーマード・ドラゴン", "アース・ドラゴン",
              "禁断"],
    "mana": 1,
    "keywords": ["ex_life", "speed_attacker", "triple_breaker"],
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
    "text": "EXライフ／スピードアタッカー／ジャストダイバー／T・ブレイカー。このクリーチャーが攻撃する時、自分の山札の上から５枚を見て、その中から２枚まで手札に加える。残りを好きな順序で山札の下に置く。その後、パワー6000以下のクリーチャーをすべて破壊してもよい。自分のターンの終わりに、このターン、クリーチャーが４体以上破壊されていれば、このターンの後に自分のターンを追加する。",
}


def test_pilot556_parse_and_skeleton(rules):
    d = _find_in(PROTO, "T1466")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1466
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _drive(e, *, destroy_yes=True, take=2):
    """T1466 で1回攻撃し、最初の charge 決定が現れるまで進める
    （シナリオは自分のターン1の攻撃フェイズから始まるため、
    最初の charge のプレイヤーが「次のターンが誰か」を示す）。
    置換の諮問（T007 の身代わり）は decline して破壊を通す。
    戻り値: (最初の charge のプレイヤー, may ログ)。"""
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
            if not state["attacked"] and "attack:T1466:player" in keys:
                state["attacked"] = True
                e.answer([keys.index("attack:T1466:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            state["choose_seen"] += 1
            if state["choose_seen"] == 1:
                e.answer(list(range(min(take, len(keys)))))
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


def _build(rules, own_small, opp_small, seed):
    return scenario.build(rules, {
        "p0": {"bz": ["T1466"] + own_small,
               "deck": ["T001"] * 20, "shield": ["T001"]},
        "p1": {"bz": opp_small,
               "shield": ["T001"] * 5, "deck": ["T001"] * 20},
        "seed": seed})


def test_pilot556_attack_looks_five_takes_two_and_destroys(rules):
    """攻撃時: 上5枚から2枚を手札に加え、残りは山札へ戻り、
    may でパワー6000以下をすべて破壊する（自他問わない）。"""
    e = _build(rules, ["T001"], ["T007"], 560)
    hand_before = len(e.zlist("hand", 0))
    deck_before = len(e.zlist("deck", 0))
    first_charge, may_log = _drive(e, destroy_yes=True)
    assert len(may_log) == 1
    assert len(e.zlist("hand", 0)) == hand_before + 2
    assert len(e.zlist("deck", 0)) == deck_before - 2
    assert _defns(e, "graveyard", 0).get("T001", 0) == 1   # 自分の小型
    assert _defns(e, "graveyard", 1).get("T007", 0) == 1   # 相手の小型
    assert _defns(e, "bz", 0).get("T1466", 0) == 1         # 本人は残る


def test_pilot556_attack_decline_destroy(rules):
    """対照: may を断れば小型クリーチャーは破壊されない。"""
    e = _build(rules, ["T001"], ["T007"], 561)
    first_charge, may_log = _drive(e, destroy_yes=False)
    assert len(may_log) == 1
    assert _defns(e, "bz", 0).get("T001", 0) == 1
    assert _defns(e, "bz", 1).get("T007", 0) == 1
    assert len(e.zlist("hand", 0)) == 2


def test_pilot556_extra_turn_when_four_destroyed(rules):
    """4体破壊されたターン終わりには追加ターンが入り、
    次の charge も自分のものになる。"""
    e = _build(rules, ["T001", "T007"], ["T001", "T007"], 562)
    first_charge, may_log = _drive(e, destroy_yes=True)
    assert first_charge == 0


def test_pilot556_no_extra_turn_when_three_destroyed(rules):
    """対照: 3体だけでは追加ターンは入らず、相手のターンになる。"""
    e = _build(rules, ["T001", "T007"], ["T001"], 563)
    first_charge, may_log = _drive(e, destroy_yes=True)
    assert first_charge == 1
