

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


def test_run_through_splits_budget_across_decks(monkeypatch):
    """予算は残りのデッキで等分して配る（先頭のデッキが使い切って後ろが毎回未測定にならない）。"""
    from dmsim.discovery import killrate as KR
    monkeypatch.setattr(KR, "pairs", lambda es, ds: [(e, d) for e in es for d in ds])
    got = []
    def m(rules, deck, es, seeds, **kw):
        got.append(kw["seconds"])
        raise RuntimeError("stop")
    KR.run_through(None, ["e"], {"a": ["x"], "b": ["x"], "c": ["x"]}, measure=m, seconds=300, log=lambda *_: None)
    import time
    assert len(got) == 3 and 80 < got[0] <= 100


def test_run_through_measures_decks_with_most_pending_first(monkeypatch):
    from dmsim.discovery import killrate as KR
    from dmsim.eval import api
    monkeypatch.setattr(KR, "pairs", lambda es, ds: [(e, d) for e in es for d in ds])
    order = []
    def fake(rules, deck, es, seeds, count_only=False, **kw):
        if count_only:
            return {"pending": {"x": 2, "y": 9, "z": 5}[deck[0]], "done": 0, "basis_hash": "h"}
        order.append(deck[0])
        raise RuntimeError("stop")
    monkeypatch.setattr(api, "measure_kill", fake)
    KR.run_through(None, ["e"], {"a": ["x"], "b": ["y"], "c": ["z"]}, seconds=300, log=lambda *_: None)
    assert order == ["y", "z", "x"]
