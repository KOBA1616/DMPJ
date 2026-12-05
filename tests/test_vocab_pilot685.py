# -*- coding: utf-8 -*-
"""第685弾: civilization_match_play — 捨てたカードと同じ文明を持つ、
コスト８以下の多色クリーチャーを１体、自分の手札から出してもよい。

対象: dm26sd1-b010 漢気の2号 ボスカツ（光・闇・火 / コスト5 / パワー4000、
メガ・コマンド・ドラゴン / 革命軍 / ハムカツ団）。text は公式行に一致
（by_product 26sd1.jsonl）。同名別刷り4件（dm24bd1-016・dm25ex2-cho036・
dm25ex3-tf17・dm25rp4-t06）はいずれも未登録で、同名・同効果（文言のみ微差:
「その捨てた手札」／「その捨てたカード」）。source.aliases に畳み込む。

形: 新語彙なし。確立形の組み合わせのみ。
- 「相手の手札を１枚見ないで選び、捨てさせる」は choose {chooser: random}
  ＋move {reason: discard}（第681弾の chooser: random 確立形）。
- 捨てたカードは move {reason: discard, as: gone} で束縛し直す
  （ゾーン移動を跨ぐ ref は as で取り直す。第629弾の教訓）。
- 「その捨てたカードと同じ文明を持つ」は filter {civs: {civs_of:
  {ref: gone}}}（第537弾の civs_of 形。civs は積集合 semantics で、
  捨てたカードが多色ならいずれか1文明の共有で合う）。
- 「コスト８以下の多色クリーチャー」は filter {types: [creature],
  multicolor: true, cost_le: 8}。
- 「出してもよい」は may＋move {to: bz, reason: put}（原文に召喚なし。
  lint の動詞判断）。

テスト上の注意:
- ボスカツは3色（光・闇・火）コスト5のため、召喚には各文明のマナが
  1枚ずつ要る。マナは T082（闇）＋T004（光）＋T005（火）×3 の5枚で、
  支払いの組み合わせは1通り（pay_mana 決定は出ない）。
- 捨てるカードは乱択のため、相手の手札は同種2枚にして結果を確定させる
  （T003×2＝水の単色）。捨てたカードの文明は水になる。
- 候補が1枚だけの選択は決定が出ず自動適用される。may の yes_no には
  [0]（yes）／[1]（no）で答える。
- 停止条件は墓地・手札・bz の状態で取る（CIP 解決直後は相手ターンに
  進むため、e.s.turn での停止は使わない）。
- 先手のターン1にはドローが無い（500.6）。初期手札は指定分のみ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1627 = {
    "id": "T1627", "name": "漢気の2号 ボスカツ型",
    "types": ["creature"], "civs": ["light", "darkness", "fire"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["メガ・コマンド・ドラゴン", "革命軍", "ハムカツ団"],
    "text": ("スピードアタッカー（このクリーチャーは召喚酔いしない）\n"
             "このクリーチャーが出た時、相手の手札を１枚見ないで選び、捨てさせる。"
             "その捨てたカードと同じ文明を持つ、コスト８以下の多色クリーチャーを１体、"
             "自分の手札から出してもよい。"),
    "keywords": ["speed_attacker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp",
                         "chooser": "random", "count": 1},
              "as": "discarded"},
             {"op": "move",
              "select": {"ref": "discarded", "count": "all"},
              "to": "graveyard", "reason": "discard", "as": "gone"},
             {"op": "may",
              "body": [{"op": "choose",
                        "select": {"zone": "hand", "owner": "you",
                                   "filter": {"types": ["creature"],
                                              "multicolor": True,
                                              "cost_le": 8,
                                              "civs": {"civs_of": {"ref": "gone"}}},
                                   "count": 1},
                        "as": "pick"},
                       {"op": "move",
                        "select": {"ref": "pick", "count": "all"},
                        "to": "bz", "reason": "put"}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist(zone, player))


def _drive(e, stop, summons=None, yes_plan=(), limit=800):
    summons = list(summons or [])
    yes_i = 0
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and summons:
            want = f"play:{summons[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                summons.pop(0)
                if stop(e):
                    return
                continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            ans = yes_plan[yes_i] if yes_i < len(yes_plan) else True
            yes_i += 1
            e.answer([0] if ans else [1])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def _setup(rules, my_hand, opp_hand):
    return setup(rules,
                 {"hand": my_hand,
                  "mana": ["T082", "T004", "T005", "T005", "T005"]},
                 {"hand": opp_hand},
                 filler="T003", deck_size=20)


def test_pilot685_parse():
    d = find(PROTO, "T1627")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1627
    parse_card(d, TABLES)


def test_pilot685_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1627)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot685_invalid_forms():
    bad = copy.deepcopy(FORM_T1627)
    bad["abilities"][0]["effect"][0]["select"]["chooser"] = "sometimes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1627)
    bad2["abilities"][0]["effect"][2]["body"][1]["reason"] = "bury"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot685_matching_multicolor_puts_out(rules):
    """水を捨てれば水の多色（T030・光水）が手札から出る。"""
    e = _setup(rules, ["T1627", "T030"], ["T003", "T003"])
    _drive(e, lambda e: _in_zone(e, "bz", 0, "T030"), summons=["T1627"])
    assert _in_zone(e, "bz", 0, "T030")
    assert _in_zone(e, "bz", 0, "T1627")
    assert len(e.zlist("hand", 1)) == 1  # 捨てた1枚（ターン開始ドローなし）
    assert len(e.zlist("graveyard", 1)) == 1


def test_pilot685_no_match_stays_in_hand(rules):
    """水を捨てても、文明が合わない多色（T1628・火自然）と
    コスト超過の多色（T1629・水火コスト9）は出ない。"""
    e = _setup(rules, ["T1627", "T1628", "T1629"], ["T003", "T003"])
    _drive(e, lambda e: e.s.turn >= 2, summons=["T1627"])
    assert _in_zone(e, "hand", 0, "T1628")
    assert _in_zone(e, "hand", 0, "T1629")
    assert not _in_zone(e, "bz", 0, "T1628")
    assert not _in_zone(e, "bz", 0, "T1629")
    assert len(e.zlist("graveyard", 1)) == 1


def test_pilot685_decline_stays_in_hand(rules):
    """may を辞退すると、合う多色があっても出ない。"""
    e = _setup(rules, ["T1627", "T030"], ["T003", "T003"])
    _drive(e, lambda e: e.s.turn >= 2, summons=["T1627"],
           yes_plan=(False,))
    assert _in_zone(e, "hand", 0, "T030")
    assert not _in_zone(e, "bz", 0, "T030")
    assert len(e.zlist("graveyard", 1)) == 1
