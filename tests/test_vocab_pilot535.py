"""語彙パイロット第535弾: w_sympathy（W・シンパシー、pure 2件）。

対象家族 w_sympathy は2枚とも「W・シンパシー」を持ち、手札の
クリーチャーすべてに同じ W・シンパシーを与える:

- W・シンパシー本体は通常シンパシーと同じ mod cost {amount, count}
  の形で書ける（第532弾ザノウハウの先例）。新規点は (1) 付与形
  （affects {zone: hand} の static から cost mod を与える。第565弾の
  J・O・E 付与＝opt_reduce と同じ受け口で、chars 集約は cost も
  合算する）、(2) 数え方の2種——ゲイル型は「自分のパワー12000以上の
  クリーチャー」（filter power_ge）、サヴェスヴァーク型は
  「自分のシールドゾーンにある表向きのカード」（bundle_of セレクタ
  ＋filter face_up。覆われた表向きカードも数える＝第148弾
  bundle_of の読み）、(3) 下限1は mod の cost_min。
- サヴェスヴァークの残りは確立形: 攻撃誘発は choose {from_top: 2,
  look} → choose {ref} → move {to: shield, face_up: true} →
  move {ref, to: mana}（第506弾・dm26rp2-022 の先例）、
  「表向きでシールドゾーンに置かれた時」は when {event: move,
  subject: {owner: you}, to: shield, face_up: true}（T052 の先例）。
  エンジン変更なし。

proto:
- T1423（ゲイル・ヴェスパー型、dm26sd1-p001）
- T1424（サヴェスヴァーク型、dm26rp3-006）
- T1425（試験用大兵: パワー12000の素クリーチャー。数え用）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

_COUNT_GAIL = {"zone": "bz", "owner": "you",
               "filter": {"types": ["creature"], "power_ge": 12000}}
_COUNT_VARK = {"bundle_of": {"zone": "shield", "owner": "you"},
               "filter": {"face_up": True}}

FORM_1423 = {
    "id": "T1423", "name": "ゲイル・ヴェスパー型",
    "types": ["creature"], "civs": ["nature"], "cost": 10,
    "power": 12000, "races": ["グランセクト"], "mana": 1,
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"cost": {"amount": -2, "count": _COUNT_GAIL}}},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"cost": {"amount": -2, "count": _COUNT_GAIL}}},
    ],
    "text": ("W・シンパシー：自分のパワー12000以上のクリーチャー"
             "（このカードの実行コストを、自分のパワー12000以上の"
             "クリーチャー１体につき２少なくする。ただしコストは"
             "０以下にならない）\n"
             "T・ブレイカー（このクリーチャーはシールドを３つブレイクする）\n"
             "自分の手札にあるクリーチャーすべてに"
             "「W・シンパシー：自分のパワー12000以上のクリーチャー」を与える。"),
}

FORM_1424 = {
    "id": "T1424", "name": "サヴェスヴァーク型",
    "types": ["creature"], "civs": ["light", "nature"], "cost": 9,
    "power": 12000,
    "races": ["ディスペクター", "マスター・ドラゴン", "メタリカ",
              "グランセクト"],
    "mana": 1,
    "keywords": ["ex_life", "triple_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"cost": {"amount": -2, "count": _COUNT_VARK},
                 "cost_min": 1}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                  "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 2,
                         "look": True, "count": "all"},
              "as": "pile"},
             {"op": "choose",
              "select": {"ref": "pile", "count": 1}, "as": "a"},
             {"op": "move",
              "select": {"ref": "a", "count": "all"},
              "to": "shield", "reason": "put", "face_up": True},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "mana", "reason": "put"}]},
        {"kind": "trigger",
         "when": {"event": "move", "subject": {"owner": "you"},
                  "to": "shield", "face_up": True},
         "effect": [{"op": "may", "body": [{"op": "draw", "count": 1}]}]},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"cost": {"amount": -2, "count": _COUNT_VARK},
                 "cost_min": 1}},
    ],
    "text": ("W・シンパシー：自分のシールドゾーンにある表向きのカード"
             "（このカードの実行コストを、自分のシールドゾーンにある"
             "表向きのカード１枚につき２少なくする。ただしコストは"
             "１以下にならない）\n"
             "EXライフ　マッハファイター　T・ブレイカー\n"
             "このクリーチャーが攻撃する時、自分の山札の上から２枚を"
             "表向きにする。その中から１枚を表向きでシールド化し、"
             "もう１枚をマナゾーンに置く。\n"
             "カードが表向きで自分のシールドゾーンに置かれた時、"
             "カードを１枚引いてもよい。\n"
             "自分の手札にあるクリーチャーすべてに"
             "「W・シンパシー：自分のシールドゾーンにある表向きのカード」"
             "を与える。"),
}


def test_parse_and_skeleton_1423():
    d = find(PROTO, "T1423")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1423


def test_parse_and_skeleton_1424():
    d = find(PROTO, "T1424")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1424


def test_pilot535_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1423, FORM_1424):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot535_invalid_forms():
    bad = copy.deepcopy(FORM_1423)
    bad["abilities"][0]["mod"]["cost"]["amount"] = "-2"   # amount は int
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1424)
    bad["abilities"][0]["mod"]["cost_min"] = "1"          # cost_min は int
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1424)
    bad["abilities"][0]["mod"]["cost"]["count"] = {
        "bundle_of": {"zone": "nowhere", "owner": "you"},
        "filter": {"face_up": True}}                      # 未知のゾーン
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _cid(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_gail_self_sympathy_counts_big_creatures(rules):
    """T1423: 手札では自分のパワー12000以上1体につき2軽減。"""
    e = setup(rules, {"hand": ["T1423"], "bz": ["T1425", "T1425"],
                      "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T1423"))["pay_cost"] == 6
    e = setup(rules, {"hand": ["T1423"], "bz": ["T1425", "T001"],
                      "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T1423"))["pay_cost"] == 8
    e = setup(rules, {"hand": ["T1423"], "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T1423"))["pay_cost"] == 10


def test_gail_grant_reduces_hand_creature(rules):
    """T1423: 場にいる間、手札のクリーチャーも同じ軽減を受ける
    （数えには付与者自身も入る）。"""
    e = setup(rules, {"bz": ["T1423"], "hand": ["T1425"],
                      "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T1425"))["pay_cost"] == 3
    e = setup(rules, {"bz": ["T1423", "T1425"], "hand": ["T1425"],
                      "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T1425"))["pay_cost"] == 1
    e = setup(rules, {"hand": ["T1425"], "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T1425"))["pay_cost"] == 5  # 対照


def _vark_with_face_up_shields(rules, n):
    e = setup(rules, {"hand": ["T1424"],
                      "shield": ["T001", "T002", "T003", "T004", "T005"],
                      "deck": ["T001"] * 10}, {})
    for c in e.zlist("shield", 0)[:n]:
        e.s.cards[c].face_up = True
    return e


def test_vark_self_sympathy_counts_face_up_shields(rules):
    """T1424: 表向きのシールド1枚につき2軽減、下限は1。"""
    e = _vark_with_face_up_shields(rules, 0)
    assert e.chars(_cid(e, "hand", 0, "T1424"))["pay_cost"] == 9
    e = _vark_with_face_up_shields(rules, 2)
    assert e.chars(_cid(e, "hand", 0, "T1424"))["pay_cost"] == 5
    e = _vark_with_face_up_shields(rules, 5)
    assert e.chars(_cid(e, "hand", 0, "T1424"))["pay_cost"] == 1  # 下限


def test_vark_covered_face_up_card_counts(rules):
    """覆われた表向きカードも「表向きのカード」に数える（bundle_of）。"""
    e = setup(rules, {"hand": ["T1424"], "shield": ["T001"],
                      "deck": ["T001"] * 12}, {})
    top = e.zlist("shield", 0)[0]
    extra = e.zlist("deck", 0)[0]
    e.s.zones["deck"][0].remove(extra)
    e.s.cards[extra].zone = "shield"
    e.s.cards[extra].top_of = top
    e.s.cards[extra].face_up = True
    e.s.cards[top].under.append(extra)
    assert e.chars(_cid(e, "hand", 0, "T1424"))["pay_cost"] == 7


def test_vark_grant_reduces_hand_creature(rules):
    """T1424: 場にいる間、手札のクリーチャーも表向きシールドで軽減
    （下限1も付与分に効く）。"""
    e = setup(rules, {"bz": ["T1424"], "hand": ["T1425"],
                      "shield": ["T001", "T002"],
                      "deck": ["T001"] * 10}, {})
    for c in e.zlist("shield", 0):
        e.s.cards[c].face_up = True
    assert e.chars(_cid(e, "hand", 0, "T1425"))["pay_cost"] == 1
    e = setup(rules, {"bz": ["T1424"], "hand": ["T1425"],
                      "shield": ["T001", "T002"],
                      "deck": ["T001"] * 10}, {})
    assert e.chars(_cid(e, "hand", 0, "T1425"))["pay_cost"] == 5  # 対照


def _fix_deck_top(e, p, defns):
    deck = e.s.zones["deck"][p]
    for i, want in enumerate(defns):
        c = next(c for c in deck if e.s.cards[c].defn == want)
        deck.remove(c)
        deck.insert(i, c)


def _attack_and_shieldize(rules, draw):
    e = setup(rules,
              {"bz": ["T1424"], "deck": ["T004", "T005"],
               "shield": ["T001"] * 3},
              {"bz": [], "shield": ["T001"] * 3})
    _fix_deck_top(e, 0, ["T004", "T005"])
    for _ in range(300):
        if e.s.result is not None:
            break
        if ("T004" in _defns(e, "shield", 0)
                and "T005" in _defns(e, "mana", 0)
                and len(e.zlist("hand", 0)) == (1 if draw else 0)):
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and "attack:T1424:player" in keys:
            e.answer([keys.index("attack:T1424:player")])
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == "T004"), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif d["kind"] == "yes_no":
            want = "yes" if draw else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return e


def test_vark_attack_shieldizes_face_up_and_draws(rules):
    """攻撃誘発: 上2枚のうち1枚を表向きでシールド化し、残りをマナへ。
    表向きで置かれたのでドロー誘発も解決する（引く）。"""
    e = _attack_and_shieldize(rules, draw=True)
    top = next(c for c in e.zlist("shield", 0)
               if e.s.cards[c].defn == "T004")
    assert e.s.cards[top].face_up is True
    assert "T005" in _defns(e, "mana", 0)
    assert len(e.zlist("hand", 0)) == 1     # ドロー誘発で1枚引いた


def test_vark_attack_draw_is_optional(rules):
    """ドロー誘発は任意: 引かないこともできる。"""
    e = _attack_and_shieldize(rules, draw=False)
    assert "T004" in _defns(e, "shield", 0)
    assert "T005" in _defns(e, "mana", 0)
    assert len(e.zlist("hand", 0)) == 0
