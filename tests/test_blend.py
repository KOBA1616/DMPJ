import yaml
from dmsim import load_rules, play_api as PA
from dmsim.engine.core import Engine
from dmsim.plan import blend
from dmsim.plan.portfolio import RoutePortfolio
from dmsim.search.leaf_eval import Weights, evaluate


def _deck(n):
    return yaml.safe_load(open(f"data/decks/{n}.yaml", encoding="utf-8"))["deck"]


def test_routes_only_for_decks_that_can_build_them():
    pf = RoutePortfolio.from_registry()
    assert [r.id for r in blend.usable_routes(pf, _deck("saga"))] == ["saga"]
    assert blend.usable_routes(pf, _deck("lock_tune")) == []


def test_weights_blend_continuously():
    calm = blend.plan_weights({"loop": 0.8, "control": 0, "deckout": 0, "threat": 0.0})
    hot = blend.plan_weights({"loop": 0.8, "control": 0, "deckout": 0, "threat": 1.0})
    assert calm["loop"] == hot["loop"] and hot["control"] > calm["control"] > -1e-9   # 脅威が上がると control が立つ、loop も残る


def test_value_fn_adds_only_bounded_terms_when_no_route(rules):
    from conftest import setup
    eng = setup(rules, {"hand": ["T001"]})
    vf = blend.make_value_fn(["T001"] * 40, routes=[])
    base = evaluate(eng, 0, Weights())
    assert 0 <= vf(eng, 0) - base <= blend.SCALE   # 追加項は 0..SCALE の範囲


def test_confidence_rises_when_opp_resources_gone(rules):
    from conftest import setup
    full = setup(rules, {"hand": ["T001"]}, {"hand": ["T001"] * 5, "shield": ["T001"] * 5})
    empty = setup(rules, {"hand": ["T001"]}, {})
    p = blend.plan_progress(full, 0, [])
    a = blend.confidence(full, 0, p, [], 0.2)["control"]
    b = blend.confidence(empty, 0, blend.plan_progress(empty, 0, []), [], 0.2)["control"]
    assert 0 <= a < b <= 1


def test_trigger_density_from_keywords(rules):
    ids = [i for i, d in rules.cards.items() if "s_trigger" in d.keywords][:1]
    assert ids and blend.trigger_density(rules, ids + ["T001"]) == 0.5


def test_milestone_progress_uses_schedule(rules):
    from conftest import setup
    eng = setup(rules, {"bz": ["T001"]})
    ms = [{"turn": 1, "all": [{"zone": "bz", "match": {"name": "T001"}, "n": 1}]},
          {"turn": 3, "all": [{"zone": "bz", "match": {"name": "T001"}, "n": 2}]}]
    assert blend.milestone_progress(eng, 0, ms, 1) == 1.0
    assert blend.milestone_progress(eng, 0, ms, 3) == 0.0   # 第3ターンの目標(2体)は未達
    assert blend.milestone_progress(eng, 0, [], 1) == 0.0
