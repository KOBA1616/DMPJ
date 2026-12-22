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


def test_chance_branches_and_put_on_top(rules):
    """分布で持つ探索（試作）: 見えない札の種類を多い順に確率つきで返し、決定化の山札の一番上をその種類にできる。"""
    from dmsim.engine.view import inject_state, state_of
    from dmsim.search.abreach import _chance_branches, _put_on_top
    from dmsim.search.infoset import determinize
    e = Engine.new_game(rules, [["T001"] * 30 + ["T002"] * 10, ["T001"] * 40], 1, first_player=0)
    br = _chance_branches(e, 0, 3)
    assert [t for t, _ in br] == ["T001", "T002"]
    assert abs(sum(p for _, p in br) - 1.0) < 1e-9 and br[0][1] > br[1][1]
    for seed in range(5):
        st = determinize(state_of(e), 0, seed)
        _put_on_top(st, 0, "T002")
        assert st.cards[st.zones["deck"][0][0]].defn == "T002"
    e2 = e.clone()
    inject_state(e2, st)
    assert sorted(e2.s.cards[c].defn for c in e2.s.zones["deck"][0] + e2.s.zones["shield"][0]) == \
        sorted(e.s.cards[c].defn for c in e.s.zones["deck"][0] + e.s.zones["shield"][0])


def test_fair_reach_chance_and_widths(rules):
    from dmsim.search.abreach import fair_reach

    class G:
        def met(self, e):
            from dmsim.engine.view import zone_counts
            return zone_counts(e, 0, "mana").get("T001", 0) >= 2
        def fraction(self, e):
            return 0.0

    assert fair_reach(_game(rules), G(), "beam", chance_k=2, width=4, max_turn=6, mode="vote")["reached"]
    assert fair_reach(_game(rules), G(), "beam", widths=(2, 8), max_turn=6, max_cands=3, mode="vote")["reached"]


def test_fair_reach_commit_eval(rules):
    """commit_eval: マナに置く/置かない（charge:T001 と pass）を、候補ごとに分布方式の分岐で続けて評価し、届く方（置く）を選ぶ。"""
    from dmsim.search.abreach import fair_reach

    class G:
        def met(self, e):
            from dmsim.engine.view import zone_counts
            return zone_counts(e, 0, "mana").get("T001", 0) >= 2

        def fraction(self, e):
            from dmsim.engine.view import zone_counts
            return min(zone_counts(e, 0, "mana").get("T001", 0), 2) / 2

    r = fair_reach(_game(rules), G(), "beam", chance_k=2, width=4, max_turn=4, commit_eval=2)
    assert r["reached"] and r["turn"] <= 3
