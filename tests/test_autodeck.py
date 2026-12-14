from collections import Counter
from dmsim.base.workspace import load_rules
from dmsim.discovery import autodeck as AD
from dmsim.eval import loop_entry as L


def test_design_decks_legal_and_keep_core():
    import os
    old = os.environ.pop('DMSIM_SKIP_CONVERTED', None)
    try:
        rules = load_rules()
        _check(rules)
    finally:
        if old is not None:
            os.environ['DMSIM_SKIP_CONVERTED'] = old


def _check(rules):
    ls = L.load("saga_v1")
    decks = AD.design_decks(rules, ls)
    assert decks
    core = AD.core_of(ls)
    for d in decks.values():
        assert len(d) == 40 and max(Counter(d).values()) <= 4
        assert all(Counter(d)[i] == n for i, n in core.items())


def test_rank_key_orders_kill_first():
    assert AD.rank_key({"kill_3_4": 0.1, "within4": 0}) > AD.rank_key({"kill_3_4": 0, "within4": 0.9})
