from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bottleneck import find_bottlenecks


def test_find_bottlenecks_shape():
    rows = [{"seed": s, "first": s % 2 == 0, "reached": s % 3 == 0, "own_turn": 5 if s % 3 == 0 else None} for s in range(1, 13)]
    out = find_bottlenecks(load_rules(), L.load("jashin_abyss"), load_deck("data/decks/jashin_abyss_user1.yaml"), rows)
    assert out and all({"name", "zone", "copies", "gap"} <= set(o) for o in out)
