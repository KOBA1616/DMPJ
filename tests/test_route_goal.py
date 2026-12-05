"""経路の段（search.route_goal）: データから読め、局面ごとに最も後ろの満たした段が数えられる。"""
from dmsim.eval import loop_entry as L
from dmsim.search import route_goal as RG


def test_load_routes():
    for name in ("saga", "akashic"):
        st = RG.load(name)
        assert len(st) == 4 and all(s.weight > 0 and s.preds for s in st)


def test_saga_entry_board_reaches_last_stage():
    import os
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        rules = load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old
    e = L.build(rules, L.load("saga"), 1)
    st = RG.load("saga")
    assert RG.reached(e, st, 0) == 4          # 入口局面は最後の段（入口）を満たす
    assert RG.route_score(e, st, 0) == sum(s.weight for s in st)


def test_needed_cards_and_partial():
    st = RG.load("saga")
    need = RG.needed_cards(st)
    assert "mana" not in need["dmrp03-s03"][1] and need["dmrp03-s03"][0] == 1   # 経路の段から導く: シャコガイルはマナで使わない


def test_ratchet_keeps_floor():
    st = RG.load("saga_v2")
    assert len(st) == 5 and any(p.get("top") for p in st[3].preds)
    # floor を渡すと局面が段を満たさなくても段3までの点が残る
    from dmsim.eval import loop_entry as L
    import os
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        rules = load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old
    from dmsim.engine.core import Engine
    e = Engine.new_game(rules, [L.deck_of(L.load("saga")), ["T001"] * 40], 0, 0)
    assert RG.reached(e, st) == 0
    assert RG.route_score(e, st, 0, floor=3) == sum(s.weight for s in st[:3])


def test_route_want_names_unmet_bz_parts():
    """route_want: 未達の段が場に要る札(鎖の起点)を返し、場に出れば外れる。"""
    import os
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        rules = load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old
    st = RG.load("saga")
    e = L.build(rules, L.load("saga"), 1)
    want = RG.route_want(st, 0)
    assert want(e, 1) == set()            # 相手側は対象外
    assert isinstance(want(e, 0), set)    # 入口局面は全段達成済みなので空
    assert want(e, 0) == set()
