"""局面の指紋（dmsim.engine.fingerprint）と列挙の strategy（置換表が既定）。"""
from dmsim.cards.defs import load_rules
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
