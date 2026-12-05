"""語彙パイロット第624弾: turn_draw_trigger
（《愛恋妖精ミルメル》「プレイヤーがターンのはじめにカードを
引いた時、そのプレイヤーは自分自身の手札を１枚、持ち主の
マナゾーンに置いてもよい。このクリーチャーは、相手プレイヤーを
攻撃できない。」、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- ターンのはじめのドローは when {event: draw, turn_draw: true}
  （第219弾）。引いたプレイヤーは when の player: you / opp
  で分ける（events.py _match_when の player 照合。第219弾は
  player: you のみ使用）。
- 手札→マナは op: mana_put（dm24ex2-082 の登録先例）。
- 「相手プレイヤーを攻撃できない」は keywords
  [cannot_attack_player]（static deny [attack_player]）。
- partial の注記「ターンのはじめのドローを他のドローと区別する
  照合が無い」は古い判定。第219弾で turn_draw が入った。
- T1549 ミルメル型: dm14-039 と同形。
踏み台: T001（手札のチャージ役）、T002（山札フィラー。
ドローで引いて mana_put の対象になる）。
may の確認は yes_no 決定で来る。候補が1枚だけの時は
選択決定が出ず自動で決まる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1549 = ("プレイヤーがターンのはじめにカードを引いた時、そのプレイヤーは"
             "自分自身の手札を１枚、持ち主のマナゾーンに置いてもよい。\n"
             "このクリーチャーは、相手プレイヤーを攻撃できない。")

FORM_1549 = {
    "id": "T1549", "name": "T1549 ミルメル型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 1, "power": 1000, "races": ["スノーフェアリー"],
    "mana": 1, "text": TEXT_1549,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "draw", "player": "you",
                  "turn_draw": True},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "mana_put",
                   "select": {"zone": "hand", "owner": "you",
                              "count": 1}}]}]},
        {"kind": "trigger",
         "when": {"event": "draw", "player": "opp",
                  "turn_draw": True},
         "effect": [
             {"op": "may", "player": "opp",
              "body": [
                  {"op": "mana_put",
                   "select": {"zone": "hand", "owner": "opp",
                              "count": 1}}]}]},
    ],
    "keywords": ["cannot_attack_player"],
}

MILMER = "T1549"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot624_parse_and_skeleton():
    d = find(PROTO, "T1549")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1549
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, handler, turns=5, limit=4000):
    """handler(e, d) が True を返したらその判断は処理済み。
    それ以外は既定処理（第219弾の _drive と同形）。"""
    for _ in range(limit):
        if e.s.turn > turns:
            break
        d = e.advance()
        if d is None:
            break
        if handler(e, d):
            continue
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "charge":
            # チャージは min 0 の任意決定のため既定では
            # チャージされない。先頭のカードをチャージする
            # （無ければ pass）。
            charge_keys = [k for k in keys if k != "pass"]
            if charge_keys:
                e.answer([keys.index(charge_keys[0])])
            else:
                e.answer([keys.index("pass")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def _may_handler(logs, accept):
    def h(e, d):
        if d["kind"] == "yes_no":
            logs.append((e.s.turn, d.get("player")))
            e.answer([0] if accept else [1])
            return True
        return False
    return h


def test_pilot624_own_turn_draw_mana_put(rules):
    """自分のターンのドローで may が聞かれ、受けると
    引いたカードがマナに置かれる（ターン3）。ドライブは
    1ターン分多く進むため、相手のターン4の may も記録される。"""
    logs = []
    e = setup(rules, {"bz": [MILMER], "hand": ["T001"]}, {},
              filler="T002")
    _drive(e, _may_handler(logs, True), turns=3)
    assert logs == [(2, 1), (3, 0), (4, 1)]
    # ターン1に T001 をチャージし、ターン3に引いた
    # T002 を mana_put したのでマナは2枚、手札は空。
    assert _defns(e, "mana", 0) == ["T001", "T002"]
    assert _defns(e, "hand", 0) == []


def test_pilot624_opponent_turn_draw_mana_put(rules):
    """相手のターンのドローでも may が聞かれ、相手が
    受けると相手の手札が相手のマナに置かれる（ターン2）。
    相手は指定手札が無いためチャージは無く、マナは
    mana_put の1枚だけになる。"""
    logs = []
    e = setup(rules, {"bz": [MILMER], "hand": ["T001"]}, {},
              filler="T002")
    _drive(e, _may_handler(logs, True), turns=2)
    assert logs == [(2, 1), (3, 0)]
    assert _defns(e, "mana", 1) == ["T002"]


def test_pilot624_decline(rules):
    """対照: may を断ればマナに置かれない。turns=2 にする
    （turns=3 だとターン5のチャージまで進み、断った T002 が
    チャージでマナに入ってしまう）。"""
    logs = []
    e = setup(rules, {"bz": [MILMER], "hand": ["T001"]}, {},
              filler="T002")
    _drive(e, _may_handler(logs, False), turns=2)
    assert logs == [(2, 1), (3, 0)]
    assert _defns(e, "mana", 0) == ["T001"]
    assert _defns(e, "hand", 0) == ["T002"]


def test_pilot624_cannot_attack_player(rules):
    """対照: 相手プレイヤーへの攻撃選択肢が出ない。
    相手のクリーチャーをタップしておくことで攻撃決定自体が
    出るようにする（対象が無いと攻撃フェイズが飛ばされる）。"""
    e = setup(rules, {"bz": [MILMER], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for c in e.bz_tops(0):
        e.s.cards[c].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    d = e.advance()
    assert d is not None and d["kind"] == "attack", d
    keys = [o["key"] for o in d["options"]]
    assert f"attack:{MILMER}:T001" in keys
    assert f"attack:{MILMER}:player" not in keys
