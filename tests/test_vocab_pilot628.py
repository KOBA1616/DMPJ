"""語彙パイロット第628弾: battle_lose
（《連鎖類転生目 ブロントヴェノム》「このクリーチャーまたは自分の
他の自然のドラゴンが破壊された時、そのクリーチャーよりコストが
小さいクリーチャーを１体、自分のマナゾーンからバトルゾーンに
出してもよい。このクリーチャーが、このクリーチャーよりパワーの
大きいクリーチャーとのバトルに負けた時、相手クリーチャーを
持ち主のマナゾーンに置く。」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 破壊誘発は when {event: move, to: graveyard, reason: destroy,
  subject: {owner: you, filter: {types: [creature],
  civs: [nature], race_has: ドラゴン}}}（第22189行の
  ディープ・マリーン先例と同型）。self は自然の
  ジュラシック・コマンド・ドラゴンなので、self 破壊も
  他の自然ドラゴン破壊も同じ誘発で拾う（離れた側の誘発は
  lki 経由で収集される）。
- 「それよりコストが小さい」は cost_le に
  {sum: [{cost_of: event.subject}, -1]}（第642弾の厳密な
  小なり）。マナからの出しは move {to: bz, reason: put}
  （dmex13-037 の登録先例と同型）。
- バトル敗北誘発は when {event: battle_lose, subject: self}＋
  move {ref: event.opponent, to: mana, reason: put}
  （dmr13-108《矢毒の面 イロケロ》と同文・同形。登録先例は
  「よりパワーの大きい」との比較を書かない）。
- T1553 ブロントヴェノム型: dmr15-005 と同形。
  強い攻撃役は T142（自然・13000）。
踏み台: 攻撃対象になるのはタップしたクリーチャーだけのため、
相手ターンの charge 決定で対象をタップして仕込む（第626弾）。
チャージとメインは常に pass。may は yes_no 決定。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1553 = ("このクリーチャーまたは自分の他の自然のドラゴンが破壊された時、"
             "そのクリーチャーよりコストが小さいクリーチャーを１体、自分の"
             "マナゾーンからバトルゾーンに出してもよい。このクリーチャーが、"
             "このクリーチャーよりパワーの大きいクリーチャーとのバトルに"
             "負けた時、相手クリーチャーを持ち主のマナゾーンに置く。")

FORM_1553 = {
    "id": "T1553", "name": "T1553 ブロントヴェノム型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 8, "power": 7000,
    "races": ["ジュラシック・コマンド・ドラゴン"],
    "mana": 1, "text": TEXT_1553,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["nature"],
                                         "race_has": "ドラゴン"}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "mana", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "cost_le": {"sum": [
                                             {"cost_of": "event.subject"},
                                             -1]}},
                              "count": 1},
                   "to": "bz", "reason": "put"}]}]},
        {"kind": "trigger",
         "when": {"event": "battle_lose", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"ref": "event.opponent"},
              "to": "mana", "reason": "put"}]},
    ],
    "keywords": ["double_breaker"],
}

VENOM = "T1553"
GIANT = "T142"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot628_parse_and_skeleton():
    d = find(PROTO, "T1553")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1553
    parse_card(d, TABLES)


def test_pilot628_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1553)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot628_invalid_forms():
    bad = {**FORM_1553,
           "abilities": [{**FORM_1553["abilities"][1],
                          "effect": [{**FORM_1553["abilities"][1]["effect"][0],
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
           on_decision=None, may_answer="yes"):
    """attack_plan は (player, attacker_defn, target_defn) の列。
    チャージとメインは常に pass。may は may_answer で答える。
    シールド選択は先頭を選ぶ。"""
    state = {"attacked": 0, "choose_cards": 0, "may": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if on_decision:
            on_decision(e, d)
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and state["attacked"] < len(attack_plan):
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
            state["may"] += 1
            e.answer([keys.index(may_answer)])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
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


def test_pilot628_destroy_trigger_other_dragon(rules):
    """他の自然ドラゴンが破壊されると誘発し、マナからコストの
    小さいクリーチャーを出せる。破壊された側の battle_lose
    誘発で攻撃側も持ち主のマナへ移る。"""
    e = setup(rules, {"bz": [VENOM, VENOM], "mana": ["T001"],
                      "shield": ["T001"] * 5},
              {"bz": [GIANT], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, GIANT)].entered_turn = -1

    def _tap_target(e, d):
        if e.s.turn == 2 and d["kind"] == "charge" and d.get("player") == 1:
            e.s.cards[_bz_cid(e, 0, VENOM)].tapped = True

    st = _drive(e, attack_plan=((1, GIANT, VENOM),),
                stop=lambda e: _in_zone(e, "bz", 0, "T001")
                and _in_zone(e, "mana", 1, GIANT),
                on_decision=_tap_target)
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 0, VENOM)  # 破壊された1体
    assert _in_zone(e, "bz", 0, VENOM)  # 残った1体
    assert _in_zone(e, "bz", 0, "T001")  # マナから出た
    assert _in_zone(e, "mana", 1, GIANT)  # 攻撃側は持ち主のマナへ
    assert st["may"] >= 1


def test_pilot628_battle_lose_self(rules):
    """自らバトルに負けると battle_lose 誘発で相手クリーチャーを
    持ち主のマナへ移す。破壊誘発の may を断るとマナの
    クリーチャーは動かない。"""
    e = setup(rules, {"bz": [VENOM], "mana": ["T001"],
                      "shield": ["T001"] * 5},
              {"bz": [GIANT], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, GIANT)].entered_turn = -1

    def _tap_target(e, d):
        if e.s.turn == 2 and d["kind"] == "charge" and d.get("player") == 1:
            e.s.cards[_bz_cid(e, 0, VENOM)].tapped = True

    st = _drive(e, attack_plan=((1, GIANT, VENOM),),
                stop=lambda e: _in_zone(e, "graveyard", 0, VENOM)
                and _in_zone(e, "mana", 1, GIANT),
                on_decision=_tap_target, may_answer="no")
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 0, VENOM)
    assert _in_zone(e, "mana", 1, GIANT)  # 攻撃側は持ち主のマナへ
    assert _in_zone(e, "mana", 0, "T001")  # may を断ったので残る
    assert st["may"] >= 1
