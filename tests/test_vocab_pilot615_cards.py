"""第615弾 attack_count_limit_next_turn の実カード
テスト。dmrp11-040《トアミ入道》の登録形照合と
実挙動。プロトテスト（tests/test_vocab_pilot615.py）
とは別 invocation で実行すること。踏み台は
プロトテストと同じ（T1531＝ジョーカーズ役、
T001×2＝相手の攻撃役）。登録形は提出形と一致
（source 以外）。Jトルネード節は partial 構築
済みで、成功分岐の action_limit だけが追加分。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TEXT = (
    "NEO進化：自分のジョーカーズ１体の上に置いてもよい。"
    "（クリーチャーが下にあれば、これをNEO進化クリーチャー"
    "として扱う）\n"
    "このクリーチャーが攻撃する時、Jトルネードしてもよい。"
    "そうしたら、次のターン、相手は１度しかクリーチャーで"
    "攻撃できない。（Jトルネード：自分の他のジョーカーズを"
    "１体、手札に戻す）")

_JOKER = {"races": ["ジョーカーズ"]}

FORM = {
    "id": "dmrp11-040", "name": "トアミ入道",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 2000, "races": ["ジョーカーズ"],
    "mana": 1, "neo": True, "evolve_from": {"races": ["ジョーカーズ"]},
    "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "if",
              "cond": {"exists": {"zone": "bz", "owner": "you",
                                  "filter": _JOKER,
                                  "exclude": {"ref": "self"}}},
              "then": [
                  {"op": "may",
                   "body": [
                       {"op": "move",
                        "select": {"zone": "bz", "owner": "you",
                                   "filter": _JOKER,
                                   "exclude": {"ref": "self"},
                                   "count": 1},
                        "to": "hand", "reason": "put",
                        "as": "jtornado"},
                       {"op": "if",
                        "cond": {"exists": {"ref": "jtornado"}},
                        "then": [
                            {"op": "action_limit",
                             "player": "opp", "attack": 1,
                             "until": "opp_next_turn"}]}]}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmrp11_040_form():
    d = find(CONV, "dmrp11-040")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmrp11-040") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, may_answer, max_steps=900):
    saw_may = False
    attacked = False
    opp_turn = 0
    opp_attacks = {}
    charges_p0 = 0
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            opp_turn += 1
        if d["kind"] == "charge" and d["player"] == 0:
            charges_p0 += 1
            if charges_p0 == 2:
                return saw_may, opp_attacks
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and "attack:dmrp11-040:player" in keys:
            e.answer([keys.index("attack:dmrp11-040:player")])
            attacked = True
        elif d["kind"] == "yes_no":
            saw_may = True
            e.answer([keys.index(may_answer)])
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T1531"]
            e.answer(idx[:1] if idx else list(range(d.get("min", 0))))
        elif d["kind"] == "attack" and d["player"] == 1:
            atk = [i for i, k in enumerate(keys)
                   if k.startswith("attack:") and k.endswith(":player")]
            if atk:
                opp_attacks[opp_turn] = opp_attacks.get(opp_turn, 0) + 1
                e.answer([atk[0]])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("自分のターン3の charge に到達しなかった")


def _setup(rules):
    return setup(rules,
                 {"bz": ["dmrp11-040", "T1531"], "shield": ["T001"] * 5},
                 {"bz": ["T001", "T001"], "shield": ["T001"] * 5},
                 filler="T001", deck_size=30)


def test_dmrp11_040_limit_applies_next_opp_turn_only(rules):
    """Jトルネード成功: 次の相手ターンは攻撃1回まで、
    その次の相手ターンでは2回攻撃できる。戻した
    ジョーカーズは手札にある。"""
    e = _setup(rules)
    saw_may, opp_attacks = _drive(e, "yes")
    assert saw_may
    assert opp_attacks.get(1) == 1
    assert opp_attacks.get(2) == 2
    assert "T1531" in _defns(e, "hand", 0)


def test_dmrp11_040_decline_no_limit(rules):
    """対照: Jトルネードを拒否すると制限は付かず、
    次の相手ターンは2回攻撃できる。"""
    e = _setup(rules)
    saw_may, opp_attacks = _drive(e, "no")
    assert saw_may
    assert opp_attacks.get(1) == 2
    assert "T1531" in _defns(e, "bz", 0)
