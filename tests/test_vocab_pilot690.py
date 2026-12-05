# -*- coding: utf-8 -*-
"""第690弾: dmsd20-011 クリスタ ＜ヴォイジャ.Star＞ — 進化クリーチャー
とタマシードの平坦コスト軽減。

対象: dmsd20-011 クリスタ ＜ヴォイジャ.Star＞（光 / コスト3 /
パワー5000、メタリカ/レインボー・ファントム/レクスターズ。
スター進化）。text は公式行に一致（by_product sd20.jsonl）。

新語彙なし。gap ラベル attack_triggered_turn_end_effect は誤記録
（by_product の公式全文に「このクリーチャーが攻撃する時、この
ターンの終わりに〜」の句は存在しない。第685弾と同パターン）。
実際の残り条項はコスト軽減句（自分の進化クリーチャーの召喚コスト
と、自分のタマシードを使うコストをそれぞれ１少なくする）で、
これはヤッタレマン（dm24bd2-016）の確立形（bz 起点の static、
affects {zone: hand, owner: you, filter: {types: [...]}}、
mod {cost: -1, cost_min: 1}）で解ける。filter の types は積集合
判定のため [evolution, tamaseed] で進化クリーチャーまたは
タマシードに当たる。自身のコストは手札では軽減されない（bz 起点
の static のみ。ヤッタレマンと同形）。スター進化は第18弾の型
（star: true＋evolve_from の any_of）。

テスト上の注意:
- pay_cost の測定は setup 直後の e.chars_ro(cid)["pay_cost"] で
  行う（第634弾・第684弾と同じ）。
- T1637 はタマシードの踏み台（コスト3・光）。タマシードの使用は
  generate で、main の選択肢は play:T1637。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1636 = {
    "id": "T1636", "name": "クリスタ型",
    "types": ["creature", "evolution"], "civs": ["light"],
    "cost": 3, "power": 5000, "mana": 1,
    "races": ["メタリカ", "レインボー・ファントム", "レクスターズ"],
    "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["light"]}]},
    "keywords": ["blocker"],
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "zone": "hand",
                     "filter": {"types": ["evolution", "tamaseed"]}},
         "mod": {"cost": -1, "cost_min": 1}},
    ],
    "text": ("スター進化：レクスターズまたは光のクリーチャー１体の上に置く。"
             "(このクリーチャーが離れる時、かわりに一番上のカードが離れる)\n"
             "ブロッカー(このクリーチャーをタップして、相手クリーチャーの攻撃先を"
             "このクリーチャーに変更してもよい)\n"
             "自分の進化クリーチャーの召喚コストと、自分のタマシードを使うコストを"
             "それぞれ１少なくする。ただし、コストは０以下にはならない。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _hand_cid(e, defn):
    return next(c for c in e.zlist("hand", 0)
                if e.s.cards[c].defn == defn)


def test_pilot690_parse():
    d = find(PROTO, "T1636")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1636
    parse_card(d, TABLES)


def test_pilot690_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1636)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot690_invalid_forms():
    bad = copy.deepcopy(FORM_T1636)
    bad["abilities"][0]["mod"]["cost"] = "bad"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1636)
    bad2["abilities"][0]["affects"]["filter"] = {"nope": True}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot690_pay_cost_evolution_reduced(rules):
    """T1636 が bz にある時、手札の進化クリーチャー T1529 の
    pay_cost は 3→2。T1636 が無い時は 3 のまま。"""
    e = setup(rules,
              {"bz": ["T1636"], "hand": ["T1529"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_hand_cid(e, "T1529"))["pay_cost"] == 2
    e2 = setup(rules,
               {"hand": ["T1529"], "shield": ["T001"] * 5},
               {"shield": ["T001"] * 5},
               filler="T001", deck_size=20)
    assert e2.chars_ro(_hand_cid(e2, "T1529"))["pay_cost"] == 3


def test_pilot690_pay_cost_tamaseed_reduced(rules):
    """T1636 が bz にある時、手札のタマシード T1637 の pay_cost は
    3→2。T1636 が無い時は 3 のまま。"""
    e = setup(rules,
              {"bz": ["T1636"], "hand": ["T1637"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_hand_cid(e, "T1637"))["pay_cost"] == 2
    e2 = setup(rules,
               {"hand": ["T1637"], "shield": ["T001"] * 5},
               {"shield": ["T001"] * 5},
               filler="T001", deck_size=20)
    assert e2.chars_ro(_hand_cid(e2, "T1637"))["pay_cost"] == 3


def test_pilot690_pay_cost_self_not_reduced_in_hand(rules):
    """手札の T1636 自身のコストは軽減されない（bz 起点の static
    のみ。ヤッタレマンと同形）。"""
    e = setup(rules,
              {"hand": ["T1636"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    assert e.chars_ro(_hand_cid(e, "T1636"))["pay_cost"] == 3
