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


class Q(P):
    def __init__(s, sig, rp, chosen, t=4):
        super().__init__(sig, rp, t)
        s.chosen = chosen


def test_role_signature_is_deck_independent():
    a = {"X1": {"kind": "chain", "root": "R1"}, "X2": {"kind": "put", "root": "X2"}}
    b = {"Y9": {"kind": "put", "root": "Y9"}, "Y8": {"kind": "chain", "root": "R7"}}   # 別デッキ・別の札
    assert R.role_signature(a) == R.role_signature(b)
    book = {}
    R.register(book, "e", [Q("s1", 0.2, a)])
    R.record(book, "e", R.sig_of(Q("s2", 0.0, b)), 5, n=8)   # 別デッキでの実測が同じ経路に積まれる
    assert book["e"][R.role_signature(a)]["reached"] == 5


def test_migrate_legacy_keys_and_sigs():
    old = {"akashic@abcd1234": {"c1=chain:r1|c2=put:c2": {"prior": 0.3, "reached": 1, "tries": 4, "turn": 5}},
           "akashic@ffff0000": {"d1=chain:r9|d2=put:d2": {"prior": 0.5, "reached": 2, "tries": 6, "turn": 4}}}
    new = R.migrate(old)
    assert list(new) == ["akashic"]
    (sg, r), = new["akashic"].items()
    assert "c1" not in sg and (r["tries"], r["reached"], r["prior"], r["turn"]) == (10, 3, 0.5, 4)
    assert R.migrate(new) == new   # 冪等


def test_dedupe_same_role_keeps_best():
    ch = {"A": {"kind": "put", "root": "A"}}
    ps = [Q("a", 0.1, ch), Q("b", 0.4, {"B": {"kind": "put", "root": "B"}})]
    assert [p.signature for p in R.dedupe(ps)] == ["b"]


def test_ingest_grows_observed_route_and_prune():
    stages = [{"name": "s0", "weight": 1, "all": [{"zone": "bz", "match": {"name": "A"}}]},
              {"name": "s1", "weight": 1, "all": [{"zone": "bz", "match": {"name": "B"}}]}, {"name": "入口", "weight": 3, "entry": "e"}]
    rows = [{"entry_turn": 4, "stage_turn": {1: 2, 0: 3}}] * 3 + [{"entry_turn": None, "stage_turn": {}}]
    book = {}
    assert R.ingest(book, "e", rows, stages) == 3
    sig, = [s for s in book["e"] if s.startswith("obs:")]
    assert book["e"][sig]["prior"] == 0.75
    rt = R.obs_route(book, "e", sig, "e", "n")
    assert [s["name"] for s in rt["stages"]][-1] == "入口" and len(rt["stages"]) == 3
    for i in range(30):
        book["e"][f"x{i}"] = {"tries": 0, "reached": 0, "prior": i / 100}
    assert R.prune(book, max_sigs=5) > 0 and len([s for s in book["e"] if not s.startswith("_")]) == 5
    assert R.choose(book, "e") is not None


def test_retention(tmp_path):
    from dmsim.base import retention as RT
    f = tmp_path / "a.jsonl"
    f.write_text("".join(f'{{"i":{i}}}\n' for i in range(100)))
    assert RT.rotate_jsonl(f, max_lines=40) == 80 and len(f.read_text().splitlines()) == 20
    assert (tmp_path / "a.jsonl.1.gz").exists()
    for i in range(5):
        (tmp_path / f"auto_{i}.yaml").write_text("x")
    import os
    os.utime(tmp_path / "auto_0.yaml", (1, 1))
    gone = RT.prune_files(tmp_path, "auto_*.yaml", 3, protect=("auto_0.yaml",))
    assert "auto_0.yaml" not in gone and len(gone) == 1


def test_ingest_ignores_planned_order():
    stages = [{"name": "a", "weight": 1, "all": [{"zone": "bz", "match": {"name": "A"}}]},
              {"name": "b", "weight": 1, "all": [{"zone": "bz", "match": {"name": "B"}}]}, {"name": "入口", "weight": 3, "entry": "e"}]
    book = {}
    R.ingest(book, "e", [{"entry_turn": 4, "stage_turn": {0: 2, 1: 3}}] * 5, stages)   # 計画どおり
    assert not [s for s in book["e"] if s.startswith("obs:")]
