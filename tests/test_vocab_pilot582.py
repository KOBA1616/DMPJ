"""語彙パイロット第582弾: largest_power_condition
（自分のターンのはじめに、バトルゾーンに他のどの
クリーチャーよりもパワーが大きい自分のクリーチャーが
あれば、山札の上から２枚を見て１枚を手札に、もう１枚を
マナゾーンに置いてもよい、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「自分のターンのはじめに」は trigger {when:
  {event: turn_start}, if: {is_turn: you}} の確立形
  （turn_start に subject: self は付けない）。
- 条件「他のどのクリーチャーよりもパワーが大きい自分の
  クリーチャーがいる」は式の組み合わせで正確に表せる:
  (1) max_power {zone: bz, owner: you} > max_power
  {zone: bz, owner: opp}（第219弾の max_power 式）、
  (2) count {zone: bz, owner: any, filter: {power_ge:
  {max_power: 自分の最大}}} == 1（自分の最大パワー以上の
  クリーチャーが場に１体だけ＝同点の身内がいても落ちる。
  フィルタの power_ge は式値を取れる FILTER_EXPR_KEYS）。
- 「上から２枚を見て１枚を手札、もう１枚をマナ」は
  choose {from_top: 2, look: true, count: all} → as 束縛
  → move {count: 1} to hand → move {count: all} to mana
  の確立形（dm24ex3-037 の登録形は手札／マナが逆）。
  全体が任意なので op may で包む。
- W・ブレイカーは keyword double_breaker。
残っていた dmr08-018 は max_power 式が入る前に
「最大パワーの条件を表す語彙が無い」とされたドリフト。
- T1502 パンダディ型: dmr08-018 と同形。
踏み台: T001（小型・山札・マナ・盾役）/ T068（相手の
中型 5000）/ T142（相手の巨獣 13000）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1502 = ("自分のターンのはじめに、バトルゾーンに他の"
             "どのクリーチャーよりもパワーが大きい自分の"
             "クリーチャーがあれば、自分の山札の上から"
             "２枚を見て、そのうちの１枚を自分の手札に"
             "加え、もう１枚をマナゾーンに置いてもよい。\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）")

_MAX_YOU = {"max_power": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}}}

FORM_1502 = {
    "id": "T1502", "name": "T1502 パンダディ型",
    "types": ["creature"], "civs": ["nature"], "cost": 7,
    "power": 7000, "races": ["ドリームメイト"], "mana": 1,
    "keywords": ["double_breaker"], "text": TEXT_1502,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_start"},
         "if": {"all": [
             {"is_turn": "you"},
             {"cmp": [_MAX_YOU, ">",
                      {"max_power": {"zone": "bz", "owner": "opp",
                                     "filter": {"types": ["creature"]}}}]},
             {"cmp": [{"count": {"zone": "bz", "owner": "any",
                                 "filter": {"types": ["creature"],
                                            "power_ge": _MAX_YOU}}},
                      "==", 1]}]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"zone": "deck", "owner": "you",
                              "from_top": 2, "look": True,
                              "count": "all"},
                   "as": "a"},
                  {"op": "move",
                   "select": {"ref": "a", "count": 1},
                   "to": "hand", "reason": "draw"},
                  {"op": "move",
                   "select": {"ref": "a", "count": "all"},
                   "to": "mana", "reason": "put"}]}]}],
}


def test_pilot582_parse_and_skeleton():
    d = find(PROTO, "T1502")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1502
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _run(rules, own_bz, foe_bz):
    """自分のターン１の charge 決定まで進める。ターン開始時
    誘発の may が提示されたら yes と答える。"""
    e = setup(rules,
              {"bz": own_bz, "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"bz": foe_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=6)
    offered = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 0:
            return e, offered
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            offered = True
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の charge に到達しなかった")


def test_pilot582_fires_when_own_creature_is_largest(rules):
    """自分の T1502（7000）が相手の最大（5000）より大きく、
    同点もいなければ、ターンのはじめに提示され、
    山札の上２枚が手札１・マナ１に分かれる
    （先攻１ターン目はドローがないため、手札の１枚は
    効果で加えた分だけ。山札は効果の２枚だけ減る）。"""
    e, offered = _run(rules, ["T1502", "T001"], ["T068"])
    assert offered
    assert _defns(e, "hand", 0).count("T001") == 1   # 効果で加えた1枚
    assert len(e.zlist("mana", 0)) == 4              # 3＋効果1
    assert len(e.zlist("deck", 0)) == 4              # 6−効果2
    assert sorted(_defns(e, "bz", 0)) == ["T001", "T1502"]


def test_pilot582_no_fire_on_tie(rules):
    """対照: 自分の最大パワーと同点のクリーチャーがもう１体
    いる（T1502 が２体）と「どのクリーチャーよりも大きい」
    を満たさず提示されない（自分の２ターン目のはじめでも
    提示されない。手札の１枚は２ターン目のドロー）。"""
    e, offered = _run(rules, ["T1502", "T1502"], ["T068"])
    assert not offered
    assert _defns(e, "hand", 0).count("T001") == 1   # ドローのみ
    assert len(e.zlist("mana", 0)) == 3
    assert len(e.zlist("deck", 0)) == 5              # 6−ドロー1


def test_pilot582_no_fire_when_opponent_is_larger(rules):
    """対照: 相手に 13000 のクリーチャーがいれば
    提示されない。"""
    e, offered = _run(rules, ["T1502"], ["T142"])
    assert not offered
    assert _defns(e, "hand", 0).count("T001") == 1
    assert len(e.zlist("mana", 0)) == 3
    assert len(e.zlist("deck", 0)) == 5
