from dmsim.discovery import routebook as R


class P:
    def __init__(s, sig, rp, t=4): s.signature, s.reach_prob, s.turn = sig, rp, t


def test_choose_switches_with_measured_rates():
    b = {}
    R.register(b, "k", [P("a", 0.10), P("b", 0.05)])
    assert R.choose(b, "k") == "a"
    R.record(b, "k", "a", 0, n=40)
    R.record(b, "k", "b", 30, n=40)   # b は実測で届いた
    assert R.choose(b, "k") == "b"


def test_save_load(tmp_path):
    b = {}
    R.register(b, "k", [P("a", 0.2)])
    f = str(tmp_path / "rb.json")
    R.save(b, f)
    assert R.load(f) == b


def test_explore_tries_untried_first():
    b = {}
    R.register(b, "k", [P("a", 0.3), P("b", 0.1)])
    R.record(b, "k", "a", 3, n=10)
    assert R.choose(b, "k", explore=True) == "b"
    R.record(b, "k", "b", 0, n=10)
    assert R.choose(b, "k", explore=True) == "a"


def test_auto_route_lookup(tmp_path, monkeypatch):
    from dmsim.eval import scorecard as SC
    from dmsim.search.api import route_goal as RG
    monkeypatch.setattr(RG, "ROUTE_DIR", tmp_path)
    assert SC.auto_route_for("e", ["a", "b"]) is None
    (tmp_path / f"{SC.auto_route_name('e', ['b', 'a'])}.yaml").write_text("stages: []")
    assert SC.auto_route_for("e", ["a", "b"]) == SC.auto_route_name("e", ["a", "b"])
