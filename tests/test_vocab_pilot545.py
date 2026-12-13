"""語彙パイロット第545弾: opponent_hand_play_limit_once_per_turn 家族の
再精査（gap ラベルの誤記録の是正）と、ブランド＜ガイアール・ゼロ.Star＞型の
コスト軽減条項のための2点の拡張。

rejects の2件（dmsd20-007 オヴ・シディア／promoy20-cp04 ブランド）の
partial の unsupported には「各ターン、相手が自身の手札からカードを出す
のは、１枚だけ」と記録されていたが、by_product の公式全文には両カードとも
その条項が存在しない（ラベルの誤記録）。実際の未表現条項は別々で:
- dmsd20-007: 攻撃時ドロー「自分のコスト4以下のクリーチャー1体につき
  カードを1枚引く」— dm24ex4-006 の確立形（repeat＋count式）で書ける。
- promoy20-cp04: コスト軽減条項（マスターB・A・D の変種）:
  「コストを3少なくし、さらに、このターン自分の他の火のクリーチャーを
  召喚していれば、追加で3少なくして召喚してもよい。そうしたら、
  このターンこのクリーチャーが攻撃する時、その攻撃の後でこの
  クリーチャーを破壊する。ただし、コストは0以下にはならない」

本弾の拡張は promoy20-cp04 用の2点:
1. 式に min / max を追加する（defs.expr 検証＋selectors.eval_expr＋
   schema.py の expr＋card.schema.json 再生成）。追加軽減の条件は
   「召喚していれば」の二値であり、turn_count の回数をそのまま
   比例させると2体以上で過剰になるため、min で上限1に抑える:
   amount = {sum: [3, {mul: [3, {min: [{turn_count: {kind: summon,
   owner: you, filter: {types: [creature], civs: [fire]}}}, 1]}]}]}。
   「他の」は評価時点で自身が未召喚のため自然に満たす（第518弾と同じ）。
2. opt_reduce.then に "attack_destroy" を追加する（defs 検証＋
   schema.py の enum＋card.schema.json 再生成＋turn.py の then 処理）。
   減らして実行したら delayed_trigger {when: {event: attack_end,
   subject: self}, effect: [destroy self]} を積む（第319弾の形A、
   dm26-055 の登録形と同形）。既存の then: destroy はターンの終わりに
   自身を破壊するもので意味が違う。

proto:
- T1441（ブランド型。スター進化を除いた同条項の型）
- T1442（火フィラー）
- T1443（ブランド型SA。攻撃後破壊の実挙動用）
"""
import copy
import json
import os
from pathlib import Path

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

AMOUNT_EXPR = {"sum": [3, {"mul": [3, {"min": [
    {"turn_count": {"kind": "summon", "owner": "you",
                    "filter": {"types": ["creature"], "civs": ["fire"]}}},
    1]}]}]}

TEXT = ("このクリーチャーを、コストを３少なくし、さらに、このターン自分の他の火のクリーチャーを召喚していれば、追加で３少なくして召喚してもよい。そうしたら、このターンこのクリーチャーが攻撃する時、その攻撃の後でこのクリーチャーを破壊する。ただし、コストは０以下にはならない。")

FORM = {
    "id": "T1441", "name": "T1441 ブランド型",
    "types": ["creature"], "civs": ["fire"], "cost": 10,
    "power": 8000, "races": ["ビートジョッキー", "レクスターズ"],
    "mana": 1, "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": AMOUNT_EXPR,
                                "then": "attack_destroy",
                                "floor": 0}}}],
    "text": TEXT,
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_parse_and_skeleton(rules):
    d = find(PROTO, "T1441")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    for cid in ("T1441", "T1442", "T1443"):
        parse_card(find(PROTO, cid), TABLES)


def test_pilot545_form_matches_json_schema():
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


def test_pilot545_invalid_forms():
    bad = copy.deepcopy(FORM)
    bad["abilities"][0]["mod"]["opt_reduce"]["then"] = "attack_destroy_all"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM)
    bad["abilities"][0]["mod"]["opt_reduce"]["amount"] = \
        {"sum": [3, {"min": []}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM)
    bad["abilities"][0]["mod"]["opt_reduce"]["amount"] = \
        {"sum": [3, {"min": 1}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot545_min_max_expr(rules):
    """式 min / max の単体評価: min は小さい方、max は大きい方。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1441"], "mana": ["T001"] * 10,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": 95})
    env = {"you": 0, "self": None, "vars": {}}
    assert e.eval_expr({"min": [5, 2, 9]}, env) == 2
    assert e.eval_expr({"max": [5, 2, 9]}, env) == 9
    assert e.eval_expr({"sum": [1, {"min": [7, 3]}]}, env) == 4


def _opt_amount_after_fire_summons(rules, n_fire):
    """火のクリーチャーを n_fire 体召喚した履歴を作り、
    T1441 の _opt_amount を測る。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1441"] + ["T1442"] * n_fire,
               "mana": ["T376", "T005"] + ["T001"] * 10,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": 96})
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T1441")
    o = {"amount": AMOUNT_EXPR, "then": "attack_destroy", "floor": 0}
    env = {"you": 0, "self": e.s.ref(cid), "vars": {}}
    assert e._opt_amount(o, [], env) == 3

    def on_bz():
        return sum(1 for c in e.zlist("bz", 0)
                   if e.s.cards[c].defn == "T1442")

    # 召喚したターン内に測る（ターンを跨ぐと turn_counters が
    # リセットされる）。フィラーは SA 持ちなので、第518弾と
    # 同じく攻撃フェイズの決定で止めれば同じターン内にいる
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        keys = [x["key"] for x in d["options"]]
        if d["kind"] == "main" and "play:T1442" in keys:
            e.answer([keys.index("play:T1442")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "attack":
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return e, o, env, on_bz()


def test_pilot545_amount_binary_bonus(rules):
    """追加軽減は「召喚していれば」の二値: 火1体で 3+3=6。
    火2体でも 6 のまま（min の二値化）— 同一ターンに2体を
    実駆動で召喚することはこのエンジンの main 構造上できない
    ため、2体目は履歴カウンタへの直接加算で単体検証する。"""
    e, o, env, played = _opt_amount_after_fire_summons(rules, 1)
    assert played == 1
    assert e._opt_amount(o, [], env) == 6
    # 2体目の召喚履歴を直接積んでも軽減額は増えない
    e.s.turn_counters["hist:summon:0"] = \
        e.s.turn_counters.get("hist:summon:0", 0) + 1
    cid2 = next(c for c in e.zlist("bz", 0)
                if e.s.cards[c].defn == "T1442")
    e.s.turn_counters.setdefault("summoned:0", []).append(cid2)
    assert e.eval_expr({"turn_count": {
        "kind": "summon", "owner": "you",
        "filter": {"types": ["creature"], "civs": ["fire"]}}}, env) == 2
    assert e._opt_amount(o, [], env) == 6


def _summon_and_attack(rules, mode, attack=True, seed=97):
    """T1443 を mode（"reduce" / "normal"）で召喚し、
    attack=True ならそのターンにプレイヤーを攻撃する。
    相手のターン開始まで進めて返す。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1443"],
               "mana": ["T376", "T005"] + ["T001"] * 10,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": seed})
    played = False
    attacked = False
    for _ in range(800):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if played and e.s.active == 1:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T1443" in keys:
            e.answer([keys.index("play:T1443")])
            played = True
        elif kind == "choose_cards" and "reduce" in keys:
            e.answer([keys.index(mode)])
        elif kind == "attack" and attack and not attacked \
                and "attack:T1443:player" in keys:
            e.answer([keys.index("attack:T1443:player")])
            attacked = True
        elif kind == "declare_strigger":
            e.answer([])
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
    return e, played, attacked


def test_pilot545_reduce_attack_destroyed_after_attack(rules):
    """reduce で召喚した T1443 は、そのターン攻撃すると
    攻撃の後で破壊される（墓地にあり、場に無い）。"""
    e, played, attacked = _summon_and_attack(rules, "reduce")
    assert played and attacked
    assert any(e.s.cards[c].defn == "T1443"
               for c in e.zlist("graveyard", 0))
    assert not any(e.s.cards[c].defn == "T1443"
                   for c in e.zlist("bz", 0))


def test_pilot545_normal_attack_not_destroyed(rules):
    """対照: normal で召喚した T1443 は攻撃しても破壊されない。"""
    e, played, attacked = _summon_and_attack(rules, "normal", seed=98)
    assert played and attacked
    assert any(e.s.cards[c].defn == "T1443"
               for c in e.zlist("bz", 0))
    assert not any(e.s.cards[c].defn == "T1443"
                   for c in e.zlist("graveyard", 0))


def test_pilot545_reduce_no_attack_not_destroyed(rules):
    """対照: reduce で召喚しても攻撃しなければ破壊されない
    （ターンの終わりに落ちる then: destroy とは違う）。"""
    e, played, attacked = _summon_and_attack(rules, "reduce",
                                             attack=False, seed=99)
    assert played and not attacked
    assert any(e.s.cards[c].defn == "T1443"
               for c in e.zlist("bz", 0))
    assert not any(e.s.cards[c].defn == "T1443"
                   for c in e.zlist("graveyard", 0))
