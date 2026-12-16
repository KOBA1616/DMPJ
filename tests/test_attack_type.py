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


def test_attack_rows_reads_registry(tmp_path):
    from dmsim.discovery.autohunt import attack_rows
    import yaml
    reg = {"entries": [{"id": "a1", "types": ["attack"], "setup": "d.yaml", "measured": {"attack": {"kill": 6, "n": 24, "kill_rate": 0.25, "kill_ci": [0.1, 0.4]}}},
                       {"id": "l1", "types": ["loop"], "measured": {}}], "rejected": []}
    p = tmp_path / "r.yaml"; p.write_text(yaml.safe_dump(reg), encoding="utf-8")
    rows = attack_rows(p)
    assert [r["id"] for r in rows] == ["a1"] and rows[0]["meets_target"]


def test_attack_type_takes_better_of_direct_and_m_route(monkeypatch):
    seen = []

    def fake(rules, deck, entries, seeds, settings=None, **kw):
        seen.append((settings.target, list(entries), settings.width))
        k = 1 if settings.target == "win" else 5
        return SimpleNamespace(n=len(seeds), kill=k, kill_rate=round(k / len(seeds), 3), kill_ci=(0.0, 0.5), causes={}, basis_hash="x"), {}
    import dmsim.eval.api as A
    monkeypatch.setattr(A, "measure_kill_with", fake)
    cand = R.Candidate(id="atk_m", name="t", split="discovered", types=["attack"], core=[{"id": "dm01-001", "part": "loop"}], win="beat",
                       setup="data/decks/saga_user_v1.yaml", entry="data/loops/entry/auto/saga_user_v1_m.json", budget=3000, seeds=list(range(1, 25)), max_turn=4)
    measured = {}
    ok = V._attack(None, cand, lambda n, o, d: o, measured)
    assert ok and measured["attack"]["route"] == "m" and measured["attack"]["kill"] == 5
    assert ("m", ["auto/saga_user_v1_m"], 1000) in seen and measured["attack"]["routes"]["win"]["kill"] == 1
