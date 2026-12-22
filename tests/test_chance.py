"""分布方式の共通部品（search.chance）: 見えない札が見えた時を偶然の分岐として扱う。"""
import random
from collections import Counter

import pytest

from dmsim.belief.pool import hidden_cids, pools
from dmsim.engine import Engine
from dmsim.engine.view import state_of
from dmsim.search import chance
from dmsim.search.bestfirst import _Settler
from dmsim.search.turn import charge_only_policy


def _game(rules, seed=1):
    return Engine.new_game(rules, [["T001"] * 24 + ["T002"] * 10 + ["T003"] * 6, ["T001"] * 40], seed, first_player=0)


def _at_draw(rules, seed=1):
    """チャージすると自分の次のターンのドローまで進む局面（1ターン目、出せる札なし）と、その答え・settle。"""
    e = _game(rules, seed)
    ts = _Settler(0, charge_only_policy, None)
    assert ts._settle(e)["kind"] == "charge"
    return e, [0], ts._settle


def _own(e):
    s = state_of(e)
    return Counter(s.cards[c].defn for z in ("deck", "shield", "hand", "mana", "graveyard") for c in s.zones[z][0])


@pytest.mark.parametrize("branches", [2, 3, 8])
def test_draw_splits_by_pool_probability(rules, branches):
    e, ps, settle = _at_draw(rules)
    dist = dict(pools(state_of(e), 0)[0].draw_dist())
    top = state_of(e).zones["deck"][0][0]
    out = chance.step(e, ps, 0, settle, branches, random.Random(0))
    assert abs(sum(p for p, _, _ in out) - 1) < 1e-9 and len(out) == min(branches, len(dist))
    for p, c, _ in out:
        assert _own(c) == _own(e)                         # 札の総数は変わらない
        assert top not in hidden_cids(state_of(c), 0)[0]   # 引いた札は見えている
        t = state_of(c).cards[top].defn
        assert p >= dist[t] - 1e-9 and (branches < len(dist) or abs(p - dist[t]) < 1e-9)


def test_no_reveal_is_single(rules):
    e, ch, _ = _at_draw(rules)
    assert [p for p, _, _ in chance.step(e, ch, 0, lambda x: x.advance(), 3, random.Random(0))] == [1.0]


def test_outcomes_ignore_true_order(rules):
    """真の山札の並びだけ違う2局面で、分岐の種類と確率が同じ（情報の壁）。"""
    from dmsim.engine.view import inject_state
    from dmsim.search.infoset import determinize
    e, ps, settle = _at_draw(rules)
    f = e.clone()
    inject_state(f, determinize(state_of(e), 0, 7))
    top = state_of(e).zones["deck"][0][0]
    a, b = ([(p, state_of(c).cards[top].defn) for p, c, _ in chance.step(x, ps, 0, settle, 2, random.Random(3))] for x in (e, f))
    assert a == b


def test_joint_reveal(rules):
    e, _, _ = _at_draw(rules)
    s = state_of(e)
    shown = s.zones["deck"][0][:3]
    outs = chance._outcomes(s, 0, 0, chance._exchangeable(s, 0, ())[0], shown, 4, random.Random(1), ())
    assert abs(sum(p for p, _ in outs) - 1) < 1e-9 and 1 <= len(outs) <= 4
    slots = chance._exchangeable(s, 0, ())[0]
    for _, want in outs:
        st = s.clone()
        chance._assign(st, slots, want)
        assert {c: st.cards[c].defn for c in shown} == want
        assert Counter(st.cards[c].defn for c in slots) == Counter(s.cards[c].defn for c in slots)


class _Mana:
    def __init__(self, card, n):
        self.card, self.n = card, n

    def met(self, e):
        from dmsim.engine.view import zone_counts
        return zone_counts(e, 0, "mana").get(self.card, 0) >= self.n

    def fraction(self, e):
        from dmsim.engine.view import zone_counts
        return min(1.0, zone_counts(e, 0, "mana").get(self.card, 0) / self.n)


@pytest.mark.parametrize("kw", [{}, {"commit": True}, {"branches": 1}, {"horizon": 6}])
def test_fair_reach_dist_reaches(rules, kw):
    from dmsim.search.reachdist import fair_reach_dist
    e = _game(rules)
    before = [state_of(e).cards[c].defn for c in state_of(e).zones["deck"][0]]
    a, b = (fair_reach_dist(e, _Mana("T001", 2), width=8, max_turn=6, **kw) for _ in range(2))
    assert a["reached"] and a["turn"] <= 6 and a["nodes"] == b["nodes"]
    assert [state_of(e).cards[c].defn for c in state_of(e).zones["deck"][0]] == before and not e.log


@pytest.mark.parametrize("seed", range(3))
def test_fair_reach_dist_ignores_hidden(rules, seed):
    """観測が同じで見えない札だけ違う2局面では、最初の自分の手が同じ（情報の壁）。"""
    from dmsim.engine.view import inject_state
    from dmsim.search.infoset import determinize
    from dmsim.search.reachdist import fair_reach_dist
    e = _game(rules, seed)
    f = e.clone()
    inject_state(f, determinize(state_of(e), 0, 99))
    picks = []
    for x in (e, f):
        r = fair_reach_dist(x, _Mana("T002", 9), width=8, max_turn=3, seed=5)
        picks.append(next(tuple(t["keys"]) for t in (r.get("engine") or r["last"]).log if t["p"] == 0))
    assert picks[0] == picks[1]


def test_expectation_beats_lucky_line(rules):
    """期待値で比べる: 届く枝の確率が高い手が上に来る（根の手の値は確率の重みつき平均で、0〜1.1 に収まる）。"""
    from dmsim.search.reachdist import search
    e, _, _ = _at_draw(rules)
    r = search(e, _Mana("T002", 2), 0, 30, 3, 3, random.Random(0), charge_only_policy)
    vs = [v for _, v in r["edges"]]
    assert vs == sorted(vs, reverse=True) and all(-0.01 <= v <= 1.1 for v in vs)
