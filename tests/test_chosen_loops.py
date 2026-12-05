"""ループ記録は採った手順のものだけ（P2 タスク4）。候補は loop_candidates、サガ型の有限ループは source=pattern。"""
import pytest

from dmsim.eval import loop_entry as L
from dmsim.eval.lockcheck import lock_probe
from dmsim.search.game import play_game
from dmsim.search.pattern_loop import find


@pytest.fixture(scope="module")
def rules():
    import os
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        return load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old


def _entry(rules, name, sd):
    ls = L.load(name)
    e = L.build(rules, ls, sd)
    return play_game(rules, L.deck_of(ls), [], sd, max_turn=1, budget=ls.source.get("budget", 200),
                     start=e, lock_judge=lock_probe)[0]








def test_normal_knight_game_has_no_loop(rules):
    from dmsim.eval.measure import load_deck
    d = load_deck("data/decks/knight_dmc.yaml")
    for sd in range(2):
        res, _ = play_game(rules, d, d, sd, first_player=sd % 2, max_turn=6, budget=100, lock_judge=lock_probe)
        assert res.loops == [] and res.origin in (None, "combat")


def _ent(kind, keys):
    return {"p": 0, "kind": kind, "choice": [0], "keys": keys}


def test_plain_repeated_plays_are_not_loops():
    # 錨（墓地・場・マナの同じ札）が無い繰り返しは再生する前に弾く（start は使われない）
    entries = [x for i in range(8) for x in (_ent("main", ["play:x"]), _ent("choose_cards", [f"hand:c{i}:0"]))]
    assert find(None, entries, 0) == []
