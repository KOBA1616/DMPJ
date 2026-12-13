

def test_run_killrate_resumes_from_state(tmp_path, monkeypatch):
    from dmsim.discovery import killrate as KR
    monkeypatch.setattr(KR, "pairs", lambda entries, decks: [(e, d) for e in entries for d in decks])
    monkeypatch.setattr(KR, "order_pairs", lambda ps, cost, **kw: (ps, []))
    calls = []
    def m(rules, e, deck, seeds, **kw):
        calls.append(e)
        return {"entry": e, "kill_estimate": 0.1, "entry_reach": 0.2, "finish_within": 0.5, "meets_target": False}, {}
    st = tmp_path / "s.json"
    decks = {"d": ["a"] * 40}
    r1 = KR.run_killrate(None, ["akashic", "akashic_hd2"], decks, measure=m, state_path=st, games=1)
    assert len(calls) == 2
    r2 = KR.run_killrate(None, ["akashic", "akashic_hd2"], decks, measure=m, state_path=st, games=1)
    assert len(calls) == 2 and all(r.get("resumed") for r in r2["rows"] if "kill_estimate" in r)
