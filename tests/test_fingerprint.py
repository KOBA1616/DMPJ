"""局面の指紋（dmsim.engine.fingerprint）と列挙の strategy（置換表が既定）。"""
from dmsim.base.workspace import load_rules
from dmsim.eval import loop_entry as LE
from dmsim.engine import closes, fingerprint

S = "dm25sd1-001"


def _jashin(monkeypatch):
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    e = LE.build(load_rules(only_approved=False), LE.load("jashin_abyss"), 1)
    while (d := e.advance())["kind"] != "attack":
        ks = [o["key"] for o in d["options"]]
        e.answer([ks.index("pass") if "pass" in ks else 0])
    return e


def test_closes_ignores_deck_only_in_one_direction():
    a = ((1,), (2,), 3, 4, 5, 10)
    assert closes(a, ((1,), (2,), 3, 4, 5, 10)) and closes(a, ((1,), (2,), 3, 4, 5, 12))
    assert not closes(a, ((1,), (2,), 3, 4, 5, 9)) and not closes(a, ((1,), (2,), 3, 4, 6, 10))


def test_fingerprint_levels_and_reduce(monkeypatch):
    e = _jashin(monkeypatch)
    lap = fingerprint(e, 0, "lap")
    assert lap[-1] == len(e.zlist("deck", 0))
    assert fingerprint(e, 0, "state") == fingerprint(e.clone(), 0, "state")
    # 選択点では直前の答えを外す（縮約）。外さない版とは別の長さの値になりうるが、同じ局面の複製は常に一致する
    assert fingerprint(e, 0, "state", reduce=False) == fingerprint(e.clone(), 0, "state", reduce=False)


def test_enumerate_tt_default_covers_dfs_cores(monkeypatch):
    from dmsim.search import compose as C
    e = _jashin(monkeypatch)
    k = f"attack:{S}:player"
    tt, n_tt = C.enumerate_moves(e, k, max_nodes=400)
    dfs, _ = C.enumerate_moves(e, k, max_nodes=400, strategy="dfs")
    assert len(tt) < len(dfs)                          # 重複した手が1つにまとまる
    assert len({m["core"] for m in tt}) >= len({m["core"] for m in dfs})   # 同じ予算で見える盤面は減らない
    assert any(m.get("again") for m in tt)
    C.enumerate_moves(e, k, max_nodes=200, strategy="bf")
    C.enumerate_moves(e, k, max_nodes=100, strategy="lds")


def test_restores_and_net_changed_match_old_definitions(monkeypatch):
    """閉路・成立の判定を指紋の上に1本化しても、旧い定義（compose.superset と kinds）と答えが同じ。"""
    from dmsim.engine import net_changed, restores
    from dmsim.search import compose as C
    e = _jashin(monkeypatch)
    c0, g0 = C.core(e), C.kinds(e, "graveyard")
    mv, _ = C.enumerate_moves(e, f"attack:{S}:player", max_nodes=300)
    assert mv
    n_true = 0
    for m in mv:
        old = C.superset(C.core(m["eng"]), c0) and C.kinds(m["eng"], "graveyard") >= g0
        new = restores((c0, g0), fingerprint(m["eng"], 0, "min"))
        assert old == new == C.restores_minimum(c0, g0, m["eng"])
        n_true += new
        assert net_changed(e, m["eng"], 0) == C._net_changed(e, m["eng"], 0)
    assert 0 < n_true < len(mv) or n_true == len(mv)   # 少なくとも1つは成立側を通る


def test_find_loops_parallel_matches_serial(monkeypatch):
    """起点ごとの探索を並列に回しても、結果は逐次と同じ（順序も同じ）。"""
    from dmsim.discovery.pipeline import _at_origin, find_loops
    from dmsim.search.origins import auto_origins
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    e = LE.build(load_rules(only_approved=False), LE.load("jashin_abyss"), 1)
    origins = [(_at_origin(e, k), k) for _, k in auto_origins(e)[:3]]
    find = dict(laps_max=1, max_nodes=300, tries=2, inner_first=True)
    ser = find_loops(origins, find, 1)
    par = find_loops(origins, find, 3)
    assert [r and r["kind"] for r in ser] == [r and r["kind"] for r in par]
    assert [r and r.get("laps") for r in ser] == [r and r.get("laps") for r in par]
