"""第629弾 battle_win_shield_break_and_shield_charge の実カードテスト。
dm24ex3-rp1006《炎怒神官 アンゲロス》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot629.py）とは別 invocation
で実行すること。登録形は提出形と一致（source.aliases 3件は
submit が canon 照合で自動追加）。
実挙動は T1554 型と同形で、実カードで次を確認する。
- 自身のバトル勝利（ハイパー）→ ブレイク＋シールド化
- 他の自分のクリーチャーのバトル勝利（ハイパー）→ ブレイク＋シールド化
- ハイパーでなければ何も起きない
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

TEXT_1006 = ("スピードアタッカー\n"
             "このクリーチャーが出た時、相手のクリーチャーをすべてタップする。\n"
             "ハイパー化：自分の他のクリーチャーを１体タップする。（自分のメインステップ中に、"
             "ハイパーモードを解放できる。ハイパーモードは次の自分のターンのはじめまで続く）")

FORM_1006 = {
    "id": "dm24ex3-rp1006", "name": "炎怒神官 アンゲロス",
    "types": ["creature"], "civs": ["light", "fire"],
    "cost": 5, "power": 5500,
    "races": ["アーマード・ガーゴイル", "超化獣"],
    "mana": 1, "keywords": ["speed_attacker"],
    "hyper": True, "text": TEXT_1006,
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"hyper": True}, "mod": {"power": 5500}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "tap",
              "select": {"zone": "bz", "owner": "opp",
                         "count": "all",
                         "filter": {"types": ["creature"]}}}]},
        {"kind": "static", "affects": "self",
         "if": {"hyper": True},
         "mod": {"grant": ["double_breaker"]}},
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"hyper": True},
         "effect": [
             {"op": "untap",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": "all"}}]},
        {"kind": "trigger",
         "when": {"event": "battle_win",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "if": {"hyper": True},
         "effect": [
             {"op": "break", "player": "opp", "count": 1},
             {"op": "move",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 1},
              "to": "shield", "reason": "charge"}]},
    ],
}

ANGELOS = "dm24ex3-rp1006"
GIANT = "T142"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot629_cards_parse(rules):
    d = find(CONV, ANGELOS)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1006
    assert d["source"]["aliases"] == [
        "dm24ex3-rp1sec09", "dm24rp1-006", "dm24rp1-sec09"]
    parse_card(d, TABLES)
    assert find(REAL_Y, ANGELOS) is None


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400,
           on_decision=None, release_hyper=False):
    state = {"attacked": 0, "choose_cards": 0,
             "choose_shields": 0, "released": False}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if on_decision:
            on_decision(e, d)
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if release_hyper and not state["released"] \
                and kind == "main" and d.get("player") == 0 \
                and e.s.turn == 1 and f"hyper:{ANGELOS}" in keys:
            state["released"] = True
            e.answer([keys.index(f"hyper:{ANGELOS}")])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    e.answer([keys.index(want)])
                    state["attacked"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            # ハイパー解放のタップ役は T001 を選ぶ（T142 をタップすると
            # 攻撃役がいなくなる）。選択肢の key は 'bz:T001:0' 形のため
            # 部分一致で探す。候補に T001 が無ければ先頭。
            idx = [i for i, k in enumerate(keys) if "T001" in k]
            e.answer([idx[0]] if idx else [0])
        elif kind == "choose_shields":
            state["choose_shields"] += 1
            e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _assert_break_and_charge(e, st):
    assert st["attacked"] == 1
    assert st["released"]
    assert _in_zone(e, "graveyard", 1, "T001")  # 敗者は破壊される
    assert st["choose_shields"] >= 1  # ブレイクの選択が出た
    assert len(e.zlist("shield", 1)) == 4  # 相手シールドが1枚減る
    # 停止は相手ターン2の charge 決定のため、手札はブレイク分＋
    # ターン2開始のドロー分の2枚
    assert len(e.zlist("hand", 1)) == 2
    assert len(e.zlist("shield", 0)) == 6  # 山札の上から1枚シールド化


def test_pilot629_cards_self_win(rules):
    """実カード: 自身のバトル勝利（ハイパー）→ ブレイク＋シールド化。"""
    e = setup(rules, {"bz": [ANGELOS, "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, ANGELOS)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, ANGELOS, "T001"),),
                stop=lambda e: e.s.turn >= 2
                and len(e.zlist("shield", 1)) == 4
                and len(e.zlist("shield", 0)) == 6,
                release_hyper=True)
    _assert_break_and_charge(e, st)


def test_pilot629_cards_other_win(rules):
    """実カード: 他の自分のクリーチャーのバトル勝利（ハイパー）でも
    ブレイク＋シールド化する（第三者観測の本領）。"""
    e = setup(rules, {"bz": [ANGELOS, GIANT, "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, GIANT)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, GIANT, "T001"),),
                stop=lambda e: e.s.turn >= 2
                and len(e.zlist("shield", 1)) == 4
                and len(e.zlist("shield", 0)) == 6,
                release_hyper=True)
    _assert_break_and_charge(e, st)
    assert _in_zone(e, "bz", 0, GIANT)  # 勝者はバトルゾーンに残る


def test_pilot629_cards_no_hyper_no_break(rules):
    """実カード: ハイパーでなければバトルに勝ってもブレイクも
    シールド化もしない。"""
    e = setup(rules, {"bz": [ANGELOS, "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, ANGELOS)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, ANGELOS, "T001"),),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"),
                release_hyper=False)
    assert st["attacked"] == 1
    assert not st["released"]
    assert _in_zone(e, "graveyard", 1, "T001")
    assert st["choose_shields"] == 0  # ブレイクの選択が出ない
    assert len(e.zlist("shield", 1)) == 5
    assert len(e.zlist("hand", 1)) == 0
    assert len(e.zlist("shield", 0)) == 5
