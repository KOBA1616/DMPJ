"""公平な M 到達の「根の手を複数の世界の平均で比べる」版（search.worldavg、試作）。"""
import pytest

from dmsim.engine import Engine
from dmsim.engine.view import inject_state, state_of, zone_counts
from dmsim.search.infoset import determinize
from dmsim.search.worldavg import fair_reach_avg


class ManaGoal:
    def __init__(self, card="T001", n=2):
        self.card, self.n = card, n

    def met(self, e):
        return zone_counts(e, 0, "mana").get(self.card, 0) >= self.n

    def fraction(self, e):
        return min(1.0, zone_counts(e, 0, "mana").get(self.card, 0) / self.n)


def _game(rules, seed=1):
    return Engine.new_game(rules, [["T001"] * 28 + ["T002"] * 12, ["T001"] * 40], seed, first_player=0)


@pytest.mark.parametrize("kw", [{}, {"halving": False}, {"commit": False}, {"worlds": 1, "horizon": 6}])
def test_reaches_simple_goal(rules, kw):
    r = fair_reach_avg(_game(rules), ManaGoal(), width=4, max_turn=6, **kw)
    assert r["reached"] and r["turn"] <= 6 and r["searches"] >= 1


def test_same_seed_same_result(rules):
    a = fair_reach_avg(_game(rules), ManaGoal("T002"), width=4, max_turn=4)
    b = fair_reach_avg(_game(rules), ManaGoal("T002"), width=4, max_turn=4)
    ka, kb = ((x.get("engine") or x.get("last")).log for x in (a, b))
    assert [x["keys"] for x in ka] == [x["keys"] for x in kb] and a["nodes"] == b["nodes"]


def test_does_not_mutate_input(rules):
    e = _game(rules)
    before = [e.s.cards[c].defn for c in e.s.zones["deck"][0]]
    fair_reach_avg(e, ManaGoal("T002"), width=4, max_turn=4)
    assert [e.s.cards[c].defn for c in e.s.zones["deck"][0]] == before and not e.log


@pytest.mark.parametrize("seed", range(3))
def test_first_choice_ignores_hidden_cards(rules, seed):
    """観測が同じで見えない札だけ違う2局面では、最初の自分の手が同じ（情報の壁）。"""
    e = _game(rules, seed)
    e2 = e.clone()
    inject_state(e2, determinize(state_of(e), 0, 99))
    picks = []
    for x in (e, e2):
        r = fair_reach_avg(x, ManaGoal("T002", 9), width=4, max_turn=2, seed=5)
        log = (r.get("engine") or r["last"]).log
        picks.append(next(tuple(t["keys"]) for t in log if t["p"] == 0))
    assert picks[0] == picks[1]
