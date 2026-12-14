from dmsim.base.workspace import load_rules as _lr
from dmsim.cards.decks import load_deck
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bottleneck import find_bottlenecks


def test_find_bottlenecks_shape():
    rows = [{"seed": s, "first": s % 2 == 0, "reached": s % 3 == 0, "own_turn": 5 if s % 3 == 0 else None} for s in range(1, 13)]
    import pytest
    try:
        out = find_bottlenecks(_lr(), L.load("jashin_abyss"), load_deck("data/decks/jashin_abyss_user1.yaml"), rows)
    except KeyError as ex:
        pytest.skip(f"テスト用カードデータに無い札: {ex}")
    assert out and all({"name", "zone", "copies", "gap"} <= set(o) for o in out)


def test_decision_turn_default_is_4():
    """3〜4Tの判定は打ち切り4T(6Tまで探すとビームが薄まり4T到達を取りこぼす)。既定を変えたら理由を残すこと。"""
    import inspect, re
    from pathlib import Path
    from dmsim.eval import reach_bound as RB
    assert RB.DECISION_OWN_TURN == 4
    assert inspect.signature(RB.reach_bound).parameters["max_own_turn"].default == 4
    root = Path(__file__).resolve().parent.parent
    for f in ("reach_bound", "reach_oracle", "rebuild_search", "reach_parts"):
        src = (root / "tools" / f"{f}.py").read_text(encoding="utf-8")
        assert "default=6" not in "".join(re.findall(r"max-own-turn[^\n]*", src)), f
    from dmsim.eval.api import MeasureSettings
    assert MeasureSettings().max_turn == 4


def test_entry_search_is_opt_in():
    """入口到達を公平な多ターン探索(fair_reach)で測る口。既定は None(従来のターン内探索のまま)"""
    import inspect
    from dmsim.eval import assemble
    from dmsim.eval.api import measure_assembly
    for f in (assemble.run_one, measure_assembly):
        assert inspect.signature(f).parameters["entry_search"].default is None


def test_any_goal_is_or_of_goals():
    from dmsim.eval.reach_bound import AnyGoal

    class G:
        def __init__(self, m, f): self.m, self.f = m, f
        def met(self, e): return self.m
        def fraction(self, e): return self.f
    assert AnyGoal([G(False, 0.2), G(True, 0.5)]).met(None)
    assert not AnyGoal([G(False, 0.2), G(False, 0.5)]).met(None)
    assert AnyGoal([G(False, 0.2), G(False, 0.5)]).fraction(None) == 0.5
