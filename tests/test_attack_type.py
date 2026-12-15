from types import SimpleNamespace
from dmsim.base import registry as R
from dmsim.eval import verify as V


def test_attack_type_uses_direct_kill_rate(monkeypatch):
    calls = {}

    def fake(rules, deck, entries, seeds, settings=None, **kw):
        calls["settings"] = settings
        return SimpleNamespace(n=len(seeds), kill=3, kill_rate=0.125, kill_ci=(0.04, 0.3), causes={"won": 3}, basis_hash="x"), {}
    import dmsim.eval.api as A
    monkeypatch.setattr(A, "measure_kill_with", fake)
    cand = R.Candidate(id="atk_t", name="t", split="discovered", types=["attack"], core=[{"id": "dm01-001", "part": "loop"}], win="beat",
                       setup="data/decks/jashin_abyss_user1.yaml", seeds=list(range(1, 25)), max_turn=4)
    checks, measured = [], {}
    ok = V._attack(None, cand, lambda n, o, d: (checks.append((n, o)), o)[1], measured)
    assert ok and calls["settings"].target == "win" and calls["settings"].max_own_turn == 4
    assert measured["values"]["attack"]["kill_rate"] == 0.125
