"""第745弾パイロット: dynamic_name_reference_filter（マナゾーンのクリーチャーと同じ名前を手札から出す）。

実カード dm24ex3-rp2010 超炎怒 アゲブロム（alias 3枚）のハイパー面:
「このクリーチャーが攻撃する時、自分のマナゾーンにあるクリーチャーと
同じ名前を持つクリーチャーを1体、自分の手札から出してもよい」

rejects では「マナゾーンのカード群を参照する動的な名前フィルタが無い」
とされていたが、新語彙なしで書ける。第763弾（捨てたカードと同じ
コスト）の形と同じく、参照するカードを先に choose で束ねてから、
filter の式で引く:
- choose {zone: mana, owner: you, filter: {types: [creature]}, count: 1}
  as: ref で、マナゾーンのクリーチャー1体を参照に取る。
- may の中で move {zone: hand, to: bz, reason: put, filter:
  {types: [creature], name: {name_of: ref}}}（name_of は第140弾。
  名前だけを読む。「出す」は召喚ではないため play_free ではなく
  move reason: put を使う）。
参照先の選び直しは探索で全分岐を辿るため、「いずれかのマナゾーンの
クリーチャーと同じ名前」という到達可能な結果の集合は変わらない。
ハイパー面の能力なので trigger に if: {hyper: true} を付ける
（第742弾の流儀）。

T1729 アゲブロム型で検証する:
(1) ハイパー時: マナに T001、手札に同名の T001 と別名の T004 →
    攻撃時に T001 が手札から出て、T004 は手札に残る。
(2) 対照（非ハイパー）: 攻撃しても何も出ない。
(3) 対照（名前が合わない）: マナが T004、手札は T001 だけ →
    ハイパー時でも何も出ない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
import yaml  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_ATK = {"kind": "trigger", "if": {"hyper": True},
        "when": {"event": "attack", "subject": "self"},
        "effect": [
            {"op": "choose",
             "select": {"zone": "mana", "owner": "you",
                        "filter": {"types": ["creature"]}, "count": 1},
             "as": "ref"},
            {"op": "may", "body": [
                {"op": "move",
                 "select": {"zone": "hand", "owner": "you", "count": 1,
                            "filter": {"types": ["creature"],
                                       "name": {"name_of": "ref"}}},
                 "to": "bz", "reason": "put"}]}]}

_BASE_YAML = """
id: dm24ex3-rp2010
name: 超炎怒 アゲブロム
types: [creature]
civs: [fire, nature]
cost: 7
power: 9000
races: [デーモン・コマンド, 超化獣]
mana: 1
keywords: [double_breaker]
hyper: true
text: 'マッハファイター / W・ブレイカー / このクリーチャーが出た時、自分の山札の上から３枚を表向きにする。その中からコストが異なるクリーチャーを好きな数、手札に加え、残りをマナゾーンに置く。 / ハイパー化：自分の他のクリーチャーを１体タップする。（自分のメインステップ中に、ハイパーモードを解放できる。ハイパーモードは次の自分のターンのはじめまで続く） / T・ブレイカー / このクリーチャーが攻撃する時、自分のマナゾーンにあるクリーチャーと同じ名前を持つクリーチャーを１体、自分の手札から出してもよい。'
abilities:
- kind: static
  affects: self
  mod: {power: 6000}
  if: {hyper: true}
- kind: trigger
  when: {event: move, to: bz, subject: self}
  effect:
  - op: modify
    select: {ref: self}
    mod: {allow: [{action: attack_creature, other: {tapped: false}}]}
    duration: end_of_turn
- kind: static
  affects: self
  mod: {grant: [triple_breaker]}
  if: {hyper: true}
- kind: trigger
  when: {event: move, to: bz, subject: self}
  effect:
  - op: choose
    select: {zone: deck, owner: you, from_top: 3, look: true, count: all}
    as: pile
  - op: move
    select: {ref: pile, filter: {types: [creature]}, count: any, distinct_costs: true}
    to: hand
    reason: put
  - op: move
    select: {ref: pile, count: all}
    to: mana
    reason: put
source:
  official: dm24ex3-rp2010
  review: pending
  aliases: [dm24ex3-rp2sec11, dm24rp2-010, dm24rp2-sec11]
"""

FORM_DM24EX3_RP2010 = yaml.safe_load(_BASE_YAML)
FORM_DM24EX3_RP2010["abilities"].append(_ATK)


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot745_parse():
    parse_card(copy.deepcopy(FORM_DM24EX3_RP2010), TABLES)
    parse_card(find(PROTO, "T1729"), TABLES)


def test_pilot745_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM24EX3_RP2010)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot745_invalid_forms():
    bad = copy.deepcopy(FORM_DM24EX3_RP2010)
    bad["abilities"][4]["effect"][1]["body"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM24EX3_RP2010)
    bad["abilities"][4]["effect"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, attack_key=None, hyper=False, pick_defns=None):
    s = e.s
    hyper_done = False
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and hyper and not hyper_done:
            hyper_done = True
            for c in s.zones["bz"][0]:
                if s.cards[c].defn == "T1729":
                    s.mut_card(c).hyper = True
        if kind == "main" and attack_key:
            # メインでは何もしない（攻撃ステップへ進める）
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "attack" and attack_key and attack_key in keys:
            e.answer([keys.index(attack_key)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            idxs = []
            if pick_defns:
                for i, o in enumerate(opts):
                    if ("cid" in o
                            and e.s.cards[o["cid"]].defn in pick_defns
                            and len(idxs) < d["max"]):
                        idxs.append(i)
            if not idxs or len(idxs) < d["min"]:
                idxs = list(range(d["min"]))
            e.answer(idxs)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.active == 1:
            return


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules, hand, mana):
    return scenario.build(rules, {
        "p0": {"bz": ["T1729"], "hand": hand, "mana": mana,
               "deck": ["T001"] * 8, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot745_hyper_puts_same_name_from_hand(rules):
    e = _setup(rules, ["T001", "T004"], ["T001", "T008", "T008"])
    _drive(e, attack_key="attack:T1729:player", hyper=True,
           pick_defns={"T001"})
    assert "T001" in _bz(e, 0)                    # 同名の T001 が手札から出た
    assert _defns(e, "hand") == ["T004"]          # 別名の T004 は残る


def test_pilot745_no_hyper_no_put(rules):
    e = _setup(rules, ["T001", "T004"], ["T001", "T008", "T008"])
    _drive(e, attack_key="attack:T1729:player", hyper=False,
           pick_defns={"T001"})
    assert "T001" not in _bz(e, 0)                # 非ハイパーでは誘発しない
    assert sorted(_defns(e, "hand")) == ["T001", "T004"]


def test_pilot745_hyper_no_matching_name(rules):
    e = _setup(rules, ["T001", "T001"], ["T004", "T008", "T008"])
    _drive(e, attack_key="attack:T1729:player", hyper=True,
           pick_defns={"T004"})
    assert "T001" not in _bz(e, 0)                # 名前が合う手札が無い
    assert _defns(e, "hand").count("T001") == 2
