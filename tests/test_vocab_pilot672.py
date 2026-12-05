# -*- coding: utf-8 -*-
"""第672弾: cost_reduction_per_base_card — 「進化元に含まれるカード１枚につき
召喚コストを２少なくする（下限２）」＋ G-NEO 進化・マッハファイター・
CIP のマナ置き＋戻し・攻撃時10枚以上で勝利。

形: 新語彙は evo_base_reduce の per: "base_cards"（エンジン変更つき）。
- 進化元依存の軽減は第234弾の evo_base_reduce（選んだ進化元が filter に
  合えば amount 軽減＝固定額）では表せない。「１枚につき」は進化元に
  含まれるカード数（進化元自身＋下のカード）に比例するため、面項目に
  per: "base_cards" を追加した（defs.py の検証＋ schema.py ＋
  card.schema.json の再生成＋ turn.py _evo_base_reduced の分岐）。
  見積り（chosen=None）は進化元の必要数ぶん多い順に数える（evo_reduce と
  同型）。Rust は evo_base_reduce を持つ札を _is_plain から外すため
  Python フォールバックになり、Rust の変更は不要（スタンプは既に陳腐化）。
- マッハファイターは keyword_patterns.yaml のパターンではなく、登録済み
  dm22rp1-071 と同型の明示 trigger（出た時、自分に allow {action:
  attack_creature, other: {tapped: false}} を duration: end_of_turn で付与）
  で書く（第445弾の combat 修正で出たターンのクリーチャー攻撃が可能）。
- CIP は partial の形そのまま: move {from_top: {sum: [{count: {under_of:
  self}}, 1]}} で山札の上から「含まれるカードの枚数」だけマナへ置き
  （from_top は式評価される）、その後マナから3枚まで手札へ戻す
  （count: 3, up_to: true）。
- 攻撃時勝利も partial の形そのまま: trigger {event: attack, subject: self}
  ＋ if {cmp: [{sum: [{count: {under_of: self}}, 1]}, >=, 10]} ＋ op: win。

テスト上の注意:
- G-NEO 進化の出し方は main の play:T1605:neo ＋ choose_evo_source
  （第33弾）。進化元は bz_tops（下のカードは候補にならない）。
- 3色（光/水/自然）の支払いには各文明のマナが1枚ずつ要る。マナは
  T1601（光）・T1606（水）・T001（自然）で揃える。支払いが1通りなら
  pay_mana 決定は出ない。
- 下限２の3色カードはコスト2では召喚できない（3文明ぶん3枚のマナが
  要るのに合計が2に一致しない）。下限の照合は _evo_base_reduced の
  直接呼び出しで行う（unit レベル）。
- 攻撃時勝利の10枚は、進化後に _stack で下を9枚に増やして作る
  （進化時に9枚の進化元を重ねるとコストが下限2になり召喚できないため）。
  _stack は test_vocab_from_under.py の同名ヘルパーと同型
  （under と top_of を直接設定する）。
- CIP のマナ戻しは choose_cards（up_to: true、min 0）で来る。0枚選ぶ。
- 停止は相手ターン2開始の charge 決定（e.s.turn == 2）で取ること。
  勝利モードはゲーム終了（advance が None を返す）で照合する。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1605 = {
    "id": "T1605", "name": "轟䡛合体 ゴルギーオージャー型",
    "types": ["creature"], "civs": ["light", "water", "nature"],
    "cost": 9, "power": 14500,
    "races": ["メカ・デル・ディネロ", "スーパーカー・ドラゴン"], "mana": 1,
    "neo": True,
    "evolve_from": {"civs": ["light", "water", "nature"]},
    "keywords": ["blocker", "triple_breaker", "g_neo"],
    "evo_base_reduce": {"amount": 2, "per": "base_cards", "min": 2},
    "text": ("このクリーチャーの召喚コストを、進化元に含まれるカード１枚につき２少なくする。ただしコストは２以下にならない。\n"
             "G-NEO進化：光、水、または自然のクリーチャー１体の上に置いてもよい。\n"
             "ブロッカーマッハファイターT・ブレイカー\n"
             "このクリーチャーが出た時、このクリーチャーに含まれるカードの枚数まで、自分の山札の上からマナゾーンに置く。その後、カードを３枚まで自分のマナゾーンから手札に戻す。\n"
             "このクリーチャーが攻撃する時、このクリーチャーに含まれるカードが10枚以上あれば、自分はゲームに勝つ。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"allow": [{"action": "attack_creature",
                                        "other": {"tapped": False}}]},
                     "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": {"sum": [{"count": {"under_of": "self"}},
                                              1]}},
              "to": "mana", "reason": "put"},
             {"op": "move",
              "select": {"zone": "mana", "owner": "you",
                         "count": 3, "up_to": True},
              "to": "hand", "reason": "return"}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "if": {"cmp": [{"sum": [{"count": {"under_of": "self"}}, 1]},
                      ">=", 10]},
         "effect": [{"op": "win", "player": "you"}]},
    ],
    "source": {"official": "pilot672", "review": "synthetic"},
}

NEO = "T1605"
BASE = "T1601"  # 進化元（光・メカ・ゴッド）
WATER = "T1606"  # 水マナ役
DUMMY = "T001"  # 自然マナ役・下敷き・相手クリーチャー


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _bz_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _stack(e, top, unders):
    e.s.cards[top].under = list(unders)
    for u in unders:
        e.s.cards[u].top_of = top


def _p1():
    return {"bz": [DUMMY], "mana": [DUMMY] * 5, "deck": [DUMMY],
            "shield": [DUMMY] * 5}


def _run(rules, mode):
    """mode == "cost1": 進化元1枚（下なし）→コスト7。7マナで進化。
    mode == "cost3": 進化元＋下2枚→コスト3。3マナで進化。
    mode == "mach": cost1 と同じ配置で、出たターンに相手の T001 を攻撃。
    mode == "win10": cost1 と同じ配置で進化後、下を9枚に増やして攻撃し勝利。
    cost1/cost3/mach は相手ターン2開始の charge 決定で照合する。
    """
    if mode == "cost1" or mode == "mach":
        p0 = {"hand": [NEO], "mana": [BASE] * 3 + [WATER] * 2 + [DUMMY] * 2,
              "bz": [BASE], "deck": [DUMMY], "shield": [DUMMY] * 5}
        n_under = 0
    elif mode == "cost3":
        p0 = {"hand": [NEO], "mana": [BASE, WATER, DUMMY],
              "bz": [BASE, DUMMY, DUMMY], "deck": [DUMMY],
              "shield": [DUMMY] * 5}
        n_under = 2
    else:  # win10
        p0 = {"hand": [NEO], "mana": [BASE] * 3 + [WATER] * 2 + [DUMMY] * 2,
              "bz": [BASE] + [DUMMY] * 8, "deck": [DUMMY],
              "shield": [DUMMY] * 5}
        n_under = 0
    e = setup(rules, p0, _p1(), filler="T001", deck_size=20)
    if n_under:
        base = _bz_cid(e, 0, BASE)
        unders = [c for c in e.bz_tops(0)
                  if e.s.cards[c].defn == DUMMY]
        _stack(e, base, unders)
    st = {"evolved": False, "stacked": False, "attacked": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        if d is None:
            if mode == "win10":
                assert e.s.result is not None, "ゲームが終わっていない"
                assert e.s.result["winner"] == 0, e.s.result
                st["checked"] = True
                return st
            raise AssertionError("ゲームが途中で終わった")
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1 and e.s.turn == 2:
            assert st["evolved"], "T1605 を進化させていない"
            neo = _bz_cid(e, 0, NEO)
            if mode == "cost1":
                assert len(e.s.cards[neo].under) == 1, \
                    e.s.cards[neo].under
                mana = e.zlist("mana", 0)
                assert len(mana) == 9, _defns(e, "mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 7
                assert len(e.zlist("deck", 0)) == 19
                assert _defns(e, "hand", 0) == []
            elif mode == "cost3":
                assert len(e.s.cards[neo].under) == 3, \
                    e.s.cards[neo].under
                mana = e.zlist("mana", 0)
                assert len(mana) == 7, _defns(e, "mana", 0)
                assert sum(1 for c in mana
                           if e.s.cards[c].tapped) == 3
                assert len(e.zlist("deck", 0)) == 17
            else:  # mach
                assert DUMMY in _defns(e, "graveyard", 1), \
                    _defns(e, "graveyard", 1)
                assert _bz_defns(e, 1) == [], _bz_defns(e, 1)
                assert len(e.s.cards[neo].under) == 1
            st["checked"] = True
            return st
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if mode == "win10" and st["evolved"] and not st["stacked"]:
                neo = _bz_cid(e, 0, NEO)
                unders = [c for c in e.bz_tops(0)
                          if e.s.cards[c].defn == DUMMY]
                assert len(unders) == 8, _bz_defns(e, 0)
                _stack(e, neo, unders)
                st["stacked"] = True
            if not st["evolved"] and f"play:{NEO}:neo" in keys:
                e.answer([keys.index(f"play:{NEO}:neo")])
                st["evolved"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_evo_source":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if mode in ("mach", "win10") and not st["attacked"]:
                hit = [i for i, k in enumerate(keys)
                       if k.startswith(f"attack:{NEO}:")
                       and not k.endswith(":player")]
                assert hit, keys
                e.answer([hit[0]])
                st["attacked"] = True
                continue
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot672_parse():
    assert parse_card(FORM_T1605, TABLES) is not None


def test_pilot672_form_matches_json_schema():
    import json
    from pathlib import Path

    import jsonschema
    schema = json.loads((Path("data") / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(FORM_T1605))
    assert errs == [], [e.message for e in errs]


def test_pilot672_invalid():
    # per の値は base_cards のみ。未知の per は DefError。
    bad = copy.deepcopy(FORM_T1605)
    bad["evo_base_reduce"] = {"amount": 2, "per": "each_card", "min": 2}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot672_cost_one_card_base(rules):
    """進化元1枚（下なし）なら2軽減でコスト7。7マナで進化できる。"""
    st = _run(rules, "cost1")
    assert st["evolved"] and st["checked"]


def test_pilot672_cost_three_card_base(rules):
    """進化元＋下2枚（計3枚）なら6軽減でコスト3。3マナで進化できる。"""
    st = _run(rules, "cost3")
    assert st["evolved"] and st["checked"]


def test_pilot672_cost_floor(rules):
    """下限2: 進化元＋下3枚（計4枚）なら 9-8=1 →下限で2。"""
    e = setup(rules,
              {"hand": [NEO], "mana": [BASE, WATER, DUMMY],
               "bz": [BASE, DUMMY, DUMMY, DUMMY], "deck": [DUMMY],
               "shield": [DUMMY] * 5},
              _p1(), filler="T001", deck_size=20)
    base = _bz_cid(e, 0, BASE)
    unders = [c for c in e.bz_tops(0) if e.s.cards[c].defn == DUMMY]
    _stack(e, base, unders)
    hand_cid = next(c for c in e.zlist("hand", 0)
                    if e.s.cards[c].defn == NEO)
    d = e.cdef(hand_cid).face(None)
    assert e._evo_base_reduced(hand_cid, None, d, None, 0,
                               chosen=[base]) == 2
    assert e._evo_base_reduced(hand_cid, None, d, None, 0) == 2


def test_pilot672_mach_fighter_entry_turn(rules):
    """マッハファイター: 出たターンにアンタップしている相手を攻撃できる。"""
    st = _run(rules, "mach")
    assert st["evolved"] and st["attacked"] and st["checked"]


def test_pilot672_cip_puts_mana_by_under_count(rules):
    """CIP: 含まれるカードの枚数だけ山札の上からマナへ置く（cost1 で2枚）。"""
    st = _run(rules, "cost1")
    assert st["evolved"] and st["checked"]


def test_pilot672_attack_win_at_ten_cards(rules):
    """攻撃時: 含まれるカードが10枚以上あれば勝利する。"""
    st = _run(rules, "win10")
    assert st["evolved"] and st["attacked"] and st["checked"]
