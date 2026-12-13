"""語彙パイロット第615弾: attack_count_limit_next_turn
（Jトルネードしたら、次のターン、相手は1度しか
クリーチャーで攻撃できない、pure 1件）。

新規語彙なし。不足分は既存 op の action_limit
（第254弾）で足りる:
- 「次のターン、相手は1度しかクリーチャーで攻撃
  できない」は {op: action_limit, player: opp,
  attack: 1, until: opp_next_turn}。呪文
  dm24rp3-061《♪2×2-4×5+17=1》のテキスト
  「次の相手のターン中、相手は一度しかクリーチャーで
  攻撃できない」と同義で、登録形もこの op そのもの。
  CIP 誘発内での使用先例は dmrp22-014。
- Jトルネード本体（攻撃誘発の if exists → may
  [move {to: hand, reason: put, as: jtornado}]）は
  partial 構築済み。追加するのは成功分岐
  if {exists: {ref: jtornado}} → [action_limit]
  の1節だけ（「そうしたら」の接続は第612弾の
  exists 分岐イディオム）。
- 過去の見送り記録（第6952行）は「相手プレイヤー
  全体への modify の当て方が未検証」という
  modify 経由の検討で、本弾の action_limit op は
  プレイヤー単位の保留として第254弾で実装済みの
  ため、前提が解消している。
- T1536 トアミ型: dmrp11-040 と同形。
踏み台: T1531（ジョーカーズ役。Jトルネードで
手札に戻る）、T001×2（相手の攻撃役2体。ブレイカー
を持たないので対戦がシールド切れで終わらない）。
シナリオは自分のターン1の attack 決定から始まる。
相手ターンの数えは charge 決定（player 1）の
出現回数で取る。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1536 = (
    "NEO進化：自分のジョーカーズ１体の上に置いてもよい。"
    "（クリーチャーが下にあれば、これをNEO進化クリーチャー"
    "として扱う）\n"
    "このクリーチャーが攻撃する時、Jトルネードしてもよい。"
    "そうしたら、次のターン、相手は１度しかクリーチャーで"
    "攻撃できない。（Jトルネード：自分の他のジョーカーズを"
    "１体、手札に戻す）")

_JOKER = {"races": ["ジョーカーズ"]}

FORM_1536 = {
    "id": "T1536", "name": "T1536 トアミ型",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 2000, "races": ["ジョーカーズ"],
    "mana": 1, "neo": True, "evolve_from": {"races": ["ジョーカーズ"]},
    "text": TEXT_1536,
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
    return load_rules()


def test_pilot615_parse_and_skeleton():
    d = find(PROTO, "T1536")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1536
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, may_answer, max_steps=900):
    """T1536 で最初の攻撃をし、Jトルネードの may に
    may_answer で答える。相手は可能な限りプレイヤー
    攻撃する。自分のターン3の charge 決定まで進め、
    (may が提示されたか, 相手ターン別の攻撃宣言回数)
    を返す。"""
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
                and not attacked and "attack:T1536:player" in keys:
            e.answer([keys.index("attack:T1536:player")])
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


def _setup(rules, with_joker=True):
    bz = ["T1536", "T1531"] if with_joker else ["T1536"]
    return setup(rules,
                 {"bz": bz, "shield": ["T001"] * 5},
                 {"bz": ["T001", "T001"], "shield": ["T001"] * 5},
                 filler="T001", deck_size=30)


def test_pilot615_limit_applies_next_opp_turn_only(rules):
    """Jトルネード成功: 次の相手ターンは攻撃1回まで。
    その次の相手ターンでは制限が切れて2回攻撃できる。
    戻したジョーカーズは手札にある。"""
    e = _setup(rules)
    saw_may, opp_attacks = _drive(e, "yes")
    assert saw_may
    assert opp_attacks.get(1) == 1
    assert opp_attacks.get(2) == 2
    assert "T1531" in _defns(e, "hand", 0)
    assert "T1531" not in _defns(e, "bz", 0)


def test_pilot615_decline_no_limit(rules):
    """対照: Jトルネードを拒否すると制限は付かず、
    次の相手ターンは2回攻撃できる。ジョーカーズは
    場に残る。"""
    e = _setup(rules)
    saw_may, opp_attacks = _drive(e, "no")
    assert saw_may
    assert opp_attacks.get(1) == 2
    assert "T1531" in _defns(e, "bz", 0)


def test_pilot615_no_other_joker_no_trigger(rules):
    """対照: 他のジョーカーズがいなければ Jトルネード
    自体が提示されず、制限も付かない。"""
    e = _setup(rules, with_joker=False)
    saw_may, opp_attacks = _drive(e, "yes")
    assert not saw_may
    assert opp_attacks.get(1) == 2
