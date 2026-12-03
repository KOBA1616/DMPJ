"""語彙パイロット第517弾: reveal_top_conditional_put
（山札の上から1枚を見て／表向きにし、
条件に合えば出す、pure 2件のうち1件）。

新規語彙・エンジン変更なし（既存語彙の
組み合わせで表す）:
- 「山札の上から1枚目を見る。それが
  コスト5以下のビートジョッキーなら出す」
  は reveal_until の limit: 1（第181弾の
  「上から1枚目を表向きにし、それが〜なら」
  の確立形）＋ hit 束への may play_free。
  束が空なら may の決定自体出ず、見た
  カードは山札の上に残る。
- 「自分の火のクリーチャーすべてに
  スピードアタッカーを与える」は static の
  mod grant（登録先例 dm26ex4-030 と同形）。
- ツインパクト呪文面「自分の手札を1枚
  選び、残りを捨てる。このターンの終わりに、
  このターン中に攻撃したクリーチャー1体に
  つき1枚引く」は choose（as: keep）→
  move の exclude {ref: keep} で残りを
  discard ＋ delayed_trigger（turn_end）で
  draw {count: {turn_count: {kind: attack,
  distinct: true}}}（「攻撃したクリーチャー
  1体につき」は体数読み＝公式QA 47928、
  第387弾）。

proto:
- T1389（メガブースト・チュリス型。
  クリーチャー面）
- T1390（「ぶっ飛び特攻ッス！」型。
  呪文面）

対象外（本弾では扱わない）:
- dm25ex4-011 BOLSHA9-銅鑼-5 は差し戻し。
  「このクリーチャーを[ff04]支払って
  召喚してもよい。そうしたら超次元ゾーンに
  置く」の [ff04] 代替コストは額が手元の
  データから確定できず、代替支払い連動の
  超次元配置も未検証の形のため。
"""
import json
import os
from pathlib import Path

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

FORM = {
    "id": "T1389", "name": "メガブースト・チュリス型",
    "types": ["creature"], "civs": ["fire"], "cost": 6,
    "power": 6000, "races": ["ビートジョッキー"], "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"],
                                "civs": ["fire"]}},
         "mod": {"grant": ["speed_attacker"]}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "reveal_until",
              "filter": {"races": ["ビートジョッキー"],
                         "cost_le": 5},
              "count": 1, "limit": 1, "as": "t"},
             {"op": "may", "body": [
                 {"op": "play_free",
                  "select": {"ref": "t", "count": 1}}]}]},
    ],
    "text": ("W・ブレイカー\n"
             "自分の火のクリーチャーすべてに「スピードアタッカー」を与える。\n"
             "このクリーチャーが攻撃する時、自分の山札の上から１枚目を見る。それがコスト５以下のビートジョッキーなら、バトルゾーンに出してもよい。"),
}

FORM_SPELL = {
    "id": "T1390", "name": "ぶっ飛び特攻ッス型",
    "types": ["spell"], "civs": ["fire"], "cost": 2, "mana": 1,
    "spell": [
        {"op": "choose",
         "select": {"zone": "hand", "owner": "you", "count": 1},
         "as": "keep"},
        {"op": "move",
         "select": {"zone": "hand", "owner": "you",
                    "exclude": {"ref": "keep"},
                    "count": "all"},
         "to": "graveyard", "reason": "discard"},
        {"op": "delayed_trigger",
         "when": {"event": "turn_end"},
         "effect": [
             {"op": "draw",
              "count": {"turn_count": {"kind": "attack",
                                       "owner": "you",
                                       "distinct": True}}}]},
    ],
    "text": ("自分の手札を１枚選び、残りを捨てる。このターンの終わりに、このターン中に攻撃したクリーチャー１体につき１枚、カードを引く。"),
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_parse_and_skeleton_creature(rules):
    d = find(PROTO, "T1389")
    assert d is not None
    assert {k: v for k, v in d.items()
            if k != "source"} == FORM


def test_parse_and_skeleton_spell(rules):
    d = find(PROTO, "T1390")
    assert d is not None
    assert {k: v for k, v in d.items()
            if k != "source"} == FORM_SPELL


def test_json_schema_accepts_both():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    sch = json.loads((ROOT / "data/schema/card.schema.json")
                     .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(sch)
    for form in (FORM, FORM_SPELL):
        errs = list(v.iter_errors(json.loads(json.dumps(form))))
        assert errs == [], (form["id"],
                            [str(e)[:200] for e in errs])


def _drive_attack(e, attacker, yn_yes=True, steps=300):
    """charge→main(pass)→attack（attacker が
    プレイヤーを攻撃）→誘発を解決し、
    相手の charge まで進める。"""
    attacked = False
    for _ in range(steps):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and attacked:
            break
        if kind == "attack" and not attacked:
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{attacker}:player"]
            if hit:
                e.answer([hit[0]])
                attacked = True
                continue
            e.answer([keys.index("pass")])
        elif kind == "yes_no":
            e.answer([keys.index("yes" if yn_yes else "no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return attacked


def test_pilot517_reveal_hit_puts_beat_jockey(rules):
    """山札の上がコスト5のビートジョッキー
    なら、攻撃時に出る。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1389"], "deck": ["T376"] * 8,
               "mana": ["T001"] * 3, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3},
        "seed": 71})
    assert _drive_attack(e, "T1389")
    assert any(e.s.cards[c].defn == "T376"
               for c in e.zlist("bz", 0))


def test_pilot517_reveal_miss_stays_on_deck(rules):
    """対照: 山札の上がビートジョッキーで
    なければ何も出ず、カードは山札の上に
    残る（手札にも行かない）。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1389"], "deck": ["T001"] * 8,
               "mana": ["T001"] * 3, "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3},
        "seed": 72})
    assert _drive_attack(e, "T1389")
    bz = [e.s.cards[c].defn for c in e.zlist("bz", 0)]
    assert bz == ["T1389"]
    top = e.zlist("deck", 0)[0]
    assert e.s.cards[top].defn == "T001"


def test_pilot517_grant_speed_attacker(rules):
    """付与: 召喚したターンでも、自分の火の
    クリーチャーは攻撃できる。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T376"], "bz": ["T1389"],
               "mana": ["T376", "T001", "T001", "T001", "T001"],
               "shield": ["T001"], "deck": ["T001"] * 6},
        "p1": {"shield": ["T001"] * 3},
        "seed": 73})
    played = False
    attack_keys = []
    for _ in range(200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T376" in keys:
            e.answer([keys.index("play:T376")])
            played = True
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack":
            attack_keys = keys
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert played
    assert "attack:T376:player" in attack_keys


def _cast_and_end_turn(rules, attackers):
    """T1390 を唱え（keep は T002）、
    attackers 体で攻撃してターンを終え、
    相手の charge 時点の手札枚数を返す。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1390", "T002", "T003", "T004"],
               "bz": ["T001", "T005"][:attackers] or ["T001"],
               "mana": ["T005", "T005", "T001"],
               "shield": ["T001"], "deck": ["T001"] * 10},
        "p1": {"shield": ["T001"] * 5},
        "seed": 74})
    cast = False
    attacked = 0
    hand_after = None
    for _ in range(400):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and cast and e.s.active == 1:
            hand_after = len(e.zlist("hand", 0))
            break
        if kind == "main" and not cast \
                and "play:T1390" in keys:
            e.answer([keys.index("play:T1390")])
            cast = True
        elif kind == "choose_cards":
            hit = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T002"]
            e.answer(hit[:1] if hit else [0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack":
            hit = [i for i, k in enumerate(keys)
                   if k.endswith(":player")
                   and attacked < attackers]
            if hit:
                e.answer([hit[0]])
                attacked += 1
            else:
                e.answer([keys.index("pass")])
        elif kind == "yes_no":
            e.answer([keys.index("no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return e, cast, attacked, hand_after


def test_pilot517_spell_keeps_one_discards_rest(rules):
    """呪文面: 手札を1枚選び、残りを捨てる。"""
    e, cast, _, _ = _cast_and_end_turn(rules, 0)
    assert cast
    hand = [e.s.cards[c].defn for c in e.zlist("hand", 0)]
    assert hand == ["T002"]
    grave = {e.s.cards[c].defn for c in e.zlist("graveyard", 0)}
    assert {"T003", "T004", "T1390"} <= grave


def test_pilot517_spell_end_draw_counts_attackers(rules):
    """呪文面: ターンの終わりに、攻撃した
    クリーチャー2体につき2枚引く
    （keep 1枚＋2枚＝3枚）。"""
    e, cast, attacked, hand_after = _cast_and_end_turn(rules, 2)
    assert cast and attacked == 2
    assert hand_after == 3


def test_pilot517_spell_end_draw_zero_without_attack(rules):
    """対照: 攻撃しなければ引かない
    （keep の1枚のまま）。"""
    e, cast, attacked, hand_after = _cast_and_end_turn(rules, 0)
    assert cast and attacked == 0
    assert hand_after == 1
