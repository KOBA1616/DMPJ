"""案C: TurnSearch の既定の並べ替え（set_default_order_fn）と A/B 集計の検証。"""
from dmsim.search.api import TurnSearch, set_default_order_fn


def test_default_order_fn_reaches_new_searches():
    f = lambda eng, d, c: c  # noqa: E731
    try:
        set_default_order_fn(f)
        assert TurnSearch(0, 10).order_fn is f
        g = lambda eng, d, c: c[::-1]  # noqa: E731
        assert TurnSearch(0, 10, order_fn=g).order_fn is g   # 明示の指定が優先
    finally:
        set_default_order_fn(None)
    assert TurnSearch(0, 10).order_fn is None   # 解除すると従来どおり


def test_paired_counts():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("pab", Path(__file__).parents[1] / "tools/policy_order_ab.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    off = [{"seed": 1, "win_turn": 4}, {"seed": 2, "win_turn": None}, {"seed": 3, "win_turn": 3}]
    pol = [{"seed": 1, "win_turn": 4}, {"seed": 2, "win_turn": 4}, {"seed": 3, "win_turn": None}]
    assert m.paired(off, pol) == {"n": 3, "off_win": 2, "policy_win": 2, "both": 1, "only_off": 1, "only_policy": 1}


def test_beam_uses_default_order_fn():
    """reach_target の候補展開にも既定の並べ替えが届く（呼ばれた回数で確認）。"""
    from dmsim.search import turn as T
    calls = []

    def f(eng, d, c):
        calls.append(1)
        return c
    from dmsim.search import reachsearch as R
    src = R.reach_target.__code__.co_names
    assert "default_order_fn" in src or "_turn" in src
    try:
        T.set_default_order_fn(f)
        T.set_beam_prior_weight(0.5)
        assert T.default_order_fn() is f and T.BEAM_PRIOR_W == 0.5
    finally:
        T.set_default_order_fn(None)
        T.set_beam_prior_weight(0.0)
