"""大局観の経路の選択（dmsim.plan.portfolio）と集計（dmsim.eval.routestats）。"""
from dmsim.base import registry
from dmsim.base.workspace import load_rules
from dmsim.engine.core import Engine
from dmsim.eval.routestats import measure_routes
from dmsim.plan.portfolio import Route, RoutePortfolio, RouteStat
from dmsim.search import route_goal

HAND = lambda n: [{"name": f"h{n}", "weight": 10, "all": [{"zone": "hand", "n": n}]}]


def _eng():
    return Engine.new_game(load_rules(), [["T001"] * 40, ["T001"] * 40], 1, first_player=0)


def _route(i, n, **kw):
    return Route(i, route_goal.from_dicts([{"name": f"s{k}", "weight": 10, "all": [{"zone": "hand", "n": k}]} for k in n], False), **kw)


def test_choose_prefers_closer_and_faster():
    e = _eng()                                 # 初手の手札5枚
    near = _route("near", [1, 2], finish_prior=0.6)     # もう最後の段まで来ている
    far = _route("far", [9, 10], finish_prior=0.6)      # 遠い
    c = RoutePortfolio([far, near]).choose(e, 0, 1)
    assert c.route == "near" and c.idx == 2 and [x[0] for x in c.ranking] == ["near", "far"]
    slow = _route("slow", [1, 2], finish_prior=0.6, win_turn_prior=8.0)
    assert RoutePortfolio([slow, near]).choose(e, 0, 1).route == "near"


def test_stats_move_the_choice_and_sticky():
    e = _eng()
    a, b = _route("a", [1], finish_prior=0.5), _route("b", [1], finish_prior=0.5)
    pf = RoutePortfolio([a, b])
    assert pf.choose(e).route == "a"
    b.stat.reach = [30, 30]; b.stat.n = 30; b.stat.wins = 28; b.stat.win_turn_sum = 56.0   # b は実測で強い
    assert pf.choose(e).route == "b"
    a.stat.reach = [30, 30]; a.stat.n = 30; a.stat.wins = 29; a.stat.win_turn_sum = 58.0   # わずかな差では乗り換えない
    assert pf.choose(e).route == "b"


def test_tracker_counts_best_stage_and_wins():
    r = _route("r", [1, 9])
    pf = RoutePortfolio([r])
    tr = pf.tracker(); tr.on_turn(_eng(), 1); tr.finish(None)
    tr = pf.tracker(); tr.on_turn(_eng(), 1); tr.finish(3)     # 最後の段に届いていない勝ちは経路の勝ちに数えない
    assert r.stat.n == 2 and r.stat.reach == [2, 2, 0] and r.stat.wins == 0
    assert r.stage_rate(1) > 0.5 > r.stage_rate(2)


def test_from_registry_reads_routes_and_stats_roundtrip(tmp_path):
    pf = RoutePortfolio.from_registry(stats_path=tmp_path / "none.yaml")
    assert {"saga", "akashic"} <= set(pf.routes)
    pf.routes["saga"].stat = RouteStat(5, [5, 4, 3, 2, 1], 1, 2.0)
    p = tmp_path / "stats.yaml"
    pf.save(p)
    again = RoutePortfolio.from_registry(stats_path=p)
    assert again.routes["saga"].stat.reach == [5, 4, 3, 2, 1] and again.routes["saga"].win_turn() == 2.0
    assert registry.load_route_stats(p)["saga"]["wins"] == 1


def test_measure_routes_runs_games(tmp_path):
    r = _route("r", [1])
    pf = RoutePortfolio([r])
    rows = measure_routes(load_rules(), ["T001"] * 40, ["T001"] * 40, [1, 2], pf, max_turn=1, budget=20, stats_path=tmp_path / "s.yaml")
    assert len(rows) == 2 and r.stat.n == 2 and r.stat.reach[0] == 2
    assert registry.load_route_stats(tmp_path / "s.yaml")["r"]["n"] == 2
