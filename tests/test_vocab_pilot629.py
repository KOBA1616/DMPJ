"""語彙パイロット第629弾: battle_win_shield_break_and_shield_charge
（《炎怒神官 アンゲロス》ハイパー面「自分のクリーチャーがバトルに
勝った時、そのクリーチャーは相手のシールドを１つブレイクする。
その後、自分の山札の上から１枚目をシールド化する。」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- バトル勝利の第三者観測は when {event: battle_win,
  subject: {owner: you, filter: {types: [creature]}}}
  （dmd15-007 の登録先例と同型）。
- ブレイクは op: break {player: opp, count: 1}
  （dmr11-047 等の登録先例と同型）。
- シールド化は move {select: {zone: deck, owner: you,
  from_top: 1}, to: shield, reason: charge}
  （多数の登録先例と同型）。
- ハイパー面限定は if: {hyper: true}（partial 構築済みの
  turn_end 誘発と同型）。
- T1554 アンゲロス型: dm24ex3-rp1006 のハイパー面と同形。
  CIP の全タップとハイパー面の battle_win 誘発を持つ。
  （partial 構築済みの static パワー／W・ブレイカー／
  ターン終わりの全アンタップは本弾の対象外）。
踏み台: T1554 はスピードアタッカーのためターン1に攻撃できる。
ハイパー解放はターン1の main で hyper:T1554 を選び、
他の自分のクリーチャー（T001）をタップする（第220弾型）。
ブレイクのシールド選択は choose_shields で先頭を選ぶ。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1554 = ("スピードアタッカー\n"
             "このクリーチャーが出た時、相手のクリーチャーをすべてタップする。\n"
             "ハイパー化：自分の他のクリーチャーを１体タップする。（自分のメインステップ中に、"
             "ハイパーモードを解放できる。ハイパーモードは次の自分のターンのはじめまで続く）\n"
             "自分のクリーチャーがバトルに勝った時、そのクリーチャーは相手のシールドを"
             "１つブレイクする。その後、自分の山札の上から１枚目をシールド化する。")

FORM_1554 = {
    "id": "T1554", "name": "T1554 アンゲロス型",
    "types": ["creature"], "civs": ["light", "fire"],
    "cost": 5, "power": 5500,
    "races": ["アーマード・ガーゴイル", "超化獣"],
    "mana": 1, "text": TEXT_1554,
    "hyper": True,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "tap",
              "select": {"zone": "bz", "owner": "opp", "count": "all",
                         "filter": {"types": ["creature"]}}}]},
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
    "keywords": ["speed_attacker"],
}

ANGELOS = "T1554"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot629_parse_and_skeleton():
    d = find(PROTO, "T1554")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1554
    parse_card(d, TABLES)


def test_pilot629_form_matches_json_schema():
    import copy
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1554)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot629_invalid_forms():
    bad = {**FORM_1554,
           "abilities": [{**FORM_1554["abilities"][1],
                          "effect": [{**FORM_1554["abilities"][1]["effect"][1],
                                      "to": "void"}]}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400,
           on_decision=None, release_hyper=False):
    """attack_plan は (player, attacker_defn, target_defn) の列。
    release_hyper が真ならターン1の main で hyper:T1554 を解放する
    （他の自分のクリーチャーをタップする choose_cards は先頭）。
    チャージとメインは常に pass。ブレイクのシールド選択は
    choose_shields で先頭を選ぶ。"""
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
            e.answer([0])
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


def test_pilot629_hyper_battle_win_breaks_and_charges(rules):
    """ハイパー解放後に自分のクリーチャーがバトルに勝つと、
    相手のシールドを１つブレイクし、山札の上から１枚目を
    シールド化する。"""
    e = setup(rules, {"bz": [ANGELOS, "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, ANGELOS)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, ANGELOS, "T001"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4
                and len(e.zlist("shield", 0)) == 6,
                release_hyper=True)
    assert st["attacked"] == 1
    assert st["released"]
    assert _in_zone(e, "graveyard", 1, "T001")  # 敗者は破壊される
    assert st["choose_shields"] >= 1  # ブレイクの選択が出た
    assert len(e.zlist("shield", 1)) == 4  # 相手シールドが1枚減る
    # 停止は相手ターン2の charge 決定のため、手札はブレイク分＋
    # ターン2開始のドロー分の2枚（第660弾の教訓と同型）
    assert len(e.zlist("hand", 1)) == 2
    assert len(e.zlist("shield", 0)) == 6  # 山札の上から1枚シールド化


def test_pilot629_no_hyper_no_break(rules):
    """対照: ハイパーでなければバトルに勝ってもブレイクも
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
