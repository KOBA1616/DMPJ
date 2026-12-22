"""勝ち切りの公平探索の分布方式（FairTurnSearch mode="dist"）。"""
import random

import pytest

from dmsim.engine import Engine
from dmsim.engine.view import inject_state, state_of
from dmsim.eval import loop_entry as L
from dmsim.search.fair import DistTurnSearch, FairTurnSearch
from dmsim.search.infoset import determinize
from dmsim.search.leaf_eval import WIN


@pytest.fixture(scope="module")
def full_rules():
    import os
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        return load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old


def _start(rules, sd=0):
    e = L.build(rules, L.load("saga"), sd)
    assert e.advance() is not None
    return e


@pytest.mark.parametrize("commit", [False, True])
def test_runs_turn_and_is_deterministic(full_rules, commit):
    e = _start(full_rules)
    before = [c.defn for c in state_of(e).cards]
    a, b = (FairTurnSearch(0, budget=20, n_det=2, seed=3, mode="dist", commit=commit).run(e) for _ in range(2))
    assert [x["keys"] for x in a.log] == [x["keys"] for x in b.log] and len(a.log) > len(e.log)
    assert [c.defn for c in state_of(e).cards] == before


def test_first_move_ignores_hidden(full_rules):
    e = _start(full_rules)
    f = e.clone()
    inject_state(f, determinize(state_of(e), 0, 77))
    n = len(e.log)
    a, b = (FairTurnSearch(0, budget=20, n_det=2, seed=4, mode="dist").run(x) for x in (e, f))
    assert [x["keys"] for x in a.log[n:] if x["p"] == 0][:1] == [x["keys"] for x in b.log[n:] if x["p"] == 0][:1]


def test_value_is_expectation(full_rules):
    """引く手の値は勝ち（1e9）と勝ちでない値の間に入りうるが、範囲は出ない。予算も超え過ぎない。"""
    e = _start(full_rules)
    ts = DistTurnSearch(0, 60, seed=1)
    leaf, st = ts.run(e)
    assert st.nodes <= 60 * 3 and leaf is not None
    vals = [v[0] for v in ts.table.values() if v is not None]
    assert vals and all(-WIN <= v <= WIN for v in vals)


def test_vote_mode_unchanged(full_rules):
    e = _start(full_rules)
    a = FairTurnSearch(0, budget=20, n_det=2, seed=3, mode="vote").run(e)
    b = FairTurnSearch(0, budget=20, n_det=2, seed=3, mode="vote").run(e)
    assert [x["keys"] for x in a.log] == [x["keys"] for x in b.log]
