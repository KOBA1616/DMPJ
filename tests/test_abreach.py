from dmsim.engine import Engine
from dmsim.search.abreach import reach_target_ab


def _game(rules, seed=1):
    return Engine.new_game(rules, [["T001"] * 40, ["T001"] * 40], seed, first_player=0)


def test_ab_reaches_simple_target(rules):
    r = reach_target_ab(_game(rules), {"mana": {"T001": 2}}, max_nodes=2000, max_turn=3)
    assert r.reached and r.turn <= 6


def test_ab_unreachable_reports_fraction(rules):
    r = reach_target_ab(_game(rules), {"hand": {"NO_SUCH_CARD": 1, "T001": 1}}, max_nodes=300, max_turn=2)
    assert not r.reached and 0.0 < r.best_fraction < 1.0


def test_fair_reach_simple(rules):
    from dmsim.search.abreach import fair_reach

    class G:
        def met(self, e):
            from dmsim.engine.view import zone_counts
            return zone_counts(e, 0, "mana").get("T001", 0) >= 2
        def fraction(self, e):
            return 0.0

    for st in ("ab", "beam"):
        r = fair_reach(_game(rules), G(), st, n_det=2, nodes=60, width=4, max_turn=6)
        assert r["reached"]
