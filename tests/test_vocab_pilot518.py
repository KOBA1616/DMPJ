"""語彙パイロット第518弾: master_bad
（マスターB・A・D、pure 2件）。

マスターB・A・D は「このクリーチャーを、
コストを2少なくし、さらに、このターンに
召喚した自分の他の火のクリーチャー1体に
つき追加で2少なくして召喚してもよい。
そうしたら、このターンの終わりに自分の
クリーチャーを1体破壊する。ただしコストは
0以下にならない」という任意の軽減つき
召喚。既存の opt_reduce 基盤（B・A・D /
J・O・E 用。第310弾ほかの then 処理まで
実装済み）に2点の拡張を入れて表す:

1. opt_reduce.amount に式を許可する
   （defs 検証＋schema＋card.schema.json
   再生成）。軽減額 =
   {sum: [2, {mul: [2, {turn_count:
   {kind: summon, owner: you, filter:
   {types: [creature], civs: [fire]}}}]}]}。
   「他の」は、評価時点でこのカード自身は
   まだ召喚されていないため自然に満たす。
   turn._opt_reduced（提示可否の見積もり）
   と turn._opt_amount（実支払い）の両方で
   式を評価する。
2. opt_reduce.then に "destroy_own" を
   追加する（ターンの終わりに自分の
   クリーチャーを1体選んで破壊する。
   既存の then: destroy は「出たクリーチャー
   自身を破壊」で意味が違う。entry_destroy
   のターン終わり版として turn.py に分岐を
   追加）。

proto:
- T1391（“罰怒“ブランド型）

対象2件とも同形（マスターB・A・D＋W・
ブレイカー＋自分の火すべてへのスピード
アタッカー付与）。付与は static の
mod grant（第517弾と同形）。
"""
import copy
import json
import os
from pathlib import Path

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

AMOUNT_EXPR = {"sum": [2, {"mul": [2, {"turn_count": {
    "kind": "summon", "owner": "you",
    "filter": {"types": ["creature"], "civs": ["fire"]}}}]}]}

FORM = {
    "id": "T1391", "name": "“罰怒“ブランド型",
    "types": ["creature"], "civs": ["fire"], "cost": 7,
    "power": 9000, "races": ["ビートジョッキー"], "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": AMOUNT_EXPR,
                                "then": "destroy_own",
                                "floor": 0}}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"],
                                "civs": ["fire"]}},
         "mod": {"grant": ["speed_attacker"]}},
    ],
    "text": ("マスターB・A・D（このクリーチャーを、コストを２少なくし、さらに、このターンに召喚した自分の他の火のクリーチャー１体につき追加で２少なくして召喚してもよい。そうしたら、このターンの終わりに自分のクリーチャーを１体破壊する。ただし、このクリーチャーのコストは０以下にはならない）\n"
             "W・ブレイカー\n"
             "自分の火のクリーチャーすべてに「スピードアタッカー」を与える。"),
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_parse_and_skeleton(rules):
    d = find(PROTO, "T1391")
    assert d is not None
    assert {k: v for k, v in d.items()
            if k != "source"} == FORM


def test_pilot518_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot518_invalid_forms():
    bad = copy.deepcopy(FORM)
    bad["abilities"][0]["mod"]["opt_reduce"]["then"] = "destroy_all"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM)
    bad["abilities"][0]["mod"]["opt_reduce"]["amount"] = \
        {"turn_count": {"kind": "fly"}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM)
    bad["abilities"][0]["mod"]["opt_reduce"]["amount"] = "2"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _summon_brand(rules, mode, first=False, seed=91):
    """T1391 を mode（"reduce" / "normal"）で
    召喚し、相手の charge まで進める。
    first=True なら先に T005（火・コスト3）を
    通常召喚しておく。ターン終わりの破壊
    選択では T001 を優先して選ぶ。"""
    mana = ["T376", "T005"] + ["T001"] * 8
    spec = {
        "p0": {"hand": ["T1391"] + (["T005"] if first else []),
               "bz": ["T001"],
               "mana": mana, "shield": ["T001"],
               "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": seed}
    e = scenario.build(rules, spec)
    played = []
    for _ in range(500):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and played and e.s.active == 1:
            break
        if kind == "main" and first \
                and "play:T005" in keys and "T005" not in played:
            e.answer([keys.index("play:T005")])
            played.append("T005")
        elif kind == "main" and "play:T1391" in keys:
            e.answer([keys.index("play:T1391")])
            played.append("T1391")
        elif kind == "choose_cards" and "reduce" in keys:
            e.answer([keys.index(mode)])
        elif kind == "choose_cards":
            hit = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T001"]
            e.answer(hit[:1] if hit else [0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return e, played


def test_pilot518_reduce_base_two_and_destroy_own(rules):
    """このターン未召喚なら軽減は2（7→5）。
    マナが5枚相当しか使えない構成でも
    reduce なら召喚でき、ターンの終わりに
    自分のクリーチャーを1体選んで破壊する
    （ここでは T1391 でなく T001 を選ぶ＝
    自身固定ではない）。"""
    e, played = _summon_brand(rules, "reduce")
    assert "T1391" in played
    assert any(e.s.cards[c].defn == "T1391"
               for c in e.zlist("bz", 0))
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("graveyard", 0))
    assert not any(e.s.cards[c].defn == "T001"
                   for c in e.zlist("bz", 0))


def test_pilot518_reduce_scales_with_summons(rules):
    """先に火のクリーチャーを1体召喚した
    ターンは軽減が 2＋2＝4（7→3）になる。
    支払い見積もり _opt_reduced の式評価で
    確認する（このエンジンは main で1枚
    プレイすると attack へ進むため、同ターン
    2枚プレイの実駆動では観測できない）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1391", "T005"],
               "mana": ["T376", "T005"] + ["T001"] * 8,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": 94})
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T1391")
    d = e.cdef(cid)
    assert e._opt_reduced(cid, None, d, None) == 5
    for _ in range(200):
        dd = e.advance()
        if dd is None:
            break
        keys = [o["key"] for o in dd["options"]]
        if dd["kind"] == "main" and "play:T005" in keys:
            e.answer([keys.index("play:T005")])
        elif dd["kind"] == "pay_mana":
            e.answer([0])
        elif dd["kind"] == "attack":
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(dd.get("min", 0))))
    assert any(e.s.cards[c].defn == "T005"
               for c in e.zlist("bz", 0))
    assert e._opt_reduced(cid, None, d, None) == 3


def test_pilot518_opt_amount_expr_value(rules):
    """軽減額の式そのものの検証: 履歴が
    無ければ2、火を1体召喚した後は4。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1391", "T005"],
               "mana": ["T376", "T005"] + ["T001"] * 8,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": 93})
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T1391")
    o = {"amount": AMOUNT_EXPR, "then": "destroy_own", "floor": 0}
    env = {"you": 0, "self": e.s.ref(cid), "vars": {}}
    assert e._opt_amount(o, [], env) == 2
    # 火のクリーチャーを1体召喚した履歴を積む
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o2["key"] for o2 in d["options"]]
        if d["kind"] == "main" and "play:T005" in keys:
            e.answer([keys.index("play:T005")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "attack":
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert any(e.s.cards[c].defn == "T005"
               for c in e.zlist("bz", 0))
    assert e._opt_amount(o, [], env) == 4


def test_pilot518_normal_no_destroy(rules):
    """対照: normal で召喚すれば、ターンの
    終わりに破壊は起きない。"""
    e, played = _summon_brand(rules, "normal", seed=92)
    assert "T1391" in played
    assert any(e.s.cards[c].defn == "T1391"
               for c in e.zlist("bz", 0))
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("bz", 0))
    assert not any(e.s.cards[c].defn == "T001"
                   for c in e.zlist("graveyard", 0))
