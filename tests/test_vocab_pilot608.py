"""語彙パイロット第608弾: cast_event_trigger
（光または水の呪文を自分の手札から唱えた時、その呪文
よりコストが小さいクリーチャーを1体、自分の手札から
バトルゾーンに出してもよい、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「自分の手札から唱えた時」は when {event: cast,
  from: hand}（第226弾。dmex18-s06 の登録形）。
- subject {owner: you, filter: {types: [spell],
  civs: [light, water]}} は dm22-036 の cast 誘発
  （civs は単独先例）に複数文明を書いた形。
- 「その呪文よりコストが小さい」は第606弾で実証した
  cast 誘発＋ move 選択フィルタの {cost_of:
  event.subject} 参照を、厳密な小なりとして
  cost_le: {sum: [{cost_of: event.subject}, -1]} に
  した形（sum に -1 を含む形は第126弾 dmrp22-023 の
  power_le 先例）。
- 「手札からバトルゾーンに出してもよい」は may
  [move {select: {zone: hand, owner: you, count: 1},
  to: bz, reason: put}]（原文に召喚が無いため
  play_free でなく move reason: put。第606弾）。
第359・432弾で cast_event_trigger は「唱えた呪文の
コスト参照が要り最小でない／未検証の複合」として
見送られたが、第606弾（ラウンド640）が cast 誘発の
選択フィルタで cost_of event.subject を実証したため、
その前提は解消した。本弾はその残り（厳密な小なり＋
自軍・文明フィルタ＋from: hand）を検証する。
- T1528 ロイヤルワン型: dmr23-006 と同形。
踏み台: T1513（光・コスト3呪文。相手のマナが自分
より多くない限り無発動）/ T003（水・コスト2呪文、
2ドロー。引くのは filler の T001＝コスト2で候補に
ならない）/ T523（火・コスト3呪文＝文明対照）/
T001（コスト2クリーチャー）/ T068（コスト3
クリーチャー）/ T1497（コスト1クリーチャー）。
候補が1枚だけの時は選択の決定自体が提示されず
自動で決まる（第606弾）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1528 = (
    "マナゾーンに置く時、このカードはタップして置く。\n"
    "光または水の呪文を自分の手札から唱えた時、その呪文より"
    "コストが小さいクリーチャーを１体、自分の手札から"
    "バトルゾーンに出してもよい。")

_LT = {"sum": [{"cost_of": "event.subject"}, -1]}

FORM_1528 = {
    "id": "T1528", "name": "T1528 ロイヤルワン型",
    "types": ["creature"], "civs": ["light", "water"], "cost": 5,
    "power": 5000, "races": ["エンジェル・ドラゴン", "革命軍"],
    "mana": 1, "text": TEXT_1528,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "cast", "from": "hand",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"],
                                         "civs": ["light", "water"]}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "cost_le": _LT},
                             "count": 1},
                  "to": "bz", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot608_parse_and_skeleton():
    d = find(PROTO, "T1528")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1528
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, caster, play_id, may_answer="yes"):
    """自分のターン1 charge から始め、caster が play_id を
    唱え、自分の誘発 may に答え、次の自分の charge 決定で
    止める。戻り値: 自分への may 提示回数。"""
    charges = 0
    prompts = 0
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges += 1
            if charges == 2:
                return prompts
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif d["kind"] == "main" and d["player"] == caster \
                and not played and play_id is not None \
                and f"play:{play_id}" in keys:
            e.answer([keys.index(f"play:{play_id}")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            e.answer([keys.index(may_answer)] if may_answer in keys
                     else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def test_pilot608_light_spell_puts_smaller_creature(rules):
    """光のコスト3呪文 T1513 を唱えると、コスト2の
    T001 を出せる。コスト3の T068 は「より小さい」
    でないため候補にならない（候補1枚で自動決定）。"""
    e = setup(rules,
              {"bz": ["T1528"], "hand": ["T1513", "T001", "T068"],
               "mana": ["T1528", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 0, "T1513")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T001", "T1528"]
    assert "T068" in _defns(e, "hand", 0)


def test_pilot608_water_spell_puts_cost1(rules):
    """水のコスト2呪文 T003 を唱えると、コスト1の
    T1497 を出せる。コスト2の T001（手札分＋ドロー分）
    は候補にならない。"""
    e = setup(rules,
              {"bz": ["T1528"], "hand": ["T003", "T1497", "T001"],
               "mana": ["T1528", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 0, "T003")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T1497", "T1528"]
    assert "T001" in _defns(e, "hand", 0)


def test_pilot608_fire_spell_does_not_trigger(rules):
    """対照: 火の呪文 T523 では誘発しない
    （subject の civs フィルタ）。"""
    e = setup(rules,
              {"bz": ["T1528"], "hand": ["T523", "T001"],
               "mana": ["T523", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 0, "T523")
    assert prompts == 0
    assert _defns(e, "bz", 0) == ["T1528"]
    assert "T001" in _defns(e, "hand", 0)


def test_pilot608_opponent_cast_does_not_trigger(rules):
    """対照: 相手が水の呪文を唱えても誘発しない
    （subject の owner: you）。"""
    e = setup(rules,
              {"bz": ["T1528"], "hand": ["T1497"],
               "mana": ["T001"] * 3, "shield": ["T001"] * 5},
              {"hand": ["T003"], "mana": ["T001", "T001"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 1, "T003")
    assert prompts == 0
    assert _defns(e, "bz", 0) == ["T1528"]
    assert "T1497" in _defns(e, "hand", 0)


def test_pilot608_decline(rules):
    """対照: may を断れば何も出ない。"""
    e = setup(rules,
              {"bz": ["T1528"], "hand": ["T1513", "T001"],
               "mana": ["T1528", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, 0, "T1513", may_answer="no")
    assert prompts == 1
    assert _defns(e, "bz", 0) == ["T1528"]
    assert "T001" in _defns(e, "hand", 0)
