"""ビームの省メモリ（bestfirst.COMPACT_BEAM: 既訪問の鍵の指紋・上位 width 件だけ持つ・親と読み取り用の写しを手放す）が、
探索の結果を変えないことの確認（2026-12-16 探索のメモリ使用量を減らす）。"""
import random

import pytest
from _conv_cache import full_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import goal as G
from dmsim.play_api import global_turns
from dmsim.search import bestfirst as bf
from dmsim.search.api import reach_target, resistance


def test_topk_keeps_same_order_as_full_sort():
    rnd = random.Random(7)
    for _ in range(500):
        n, lim = rnd.randint(0, 50), rnd.randint(0, 15)
        xs = [(rnd.choice([0.0, 1.0, -2.5, rnd.random()]), i, object()) for i in range(n)]
        t = bf.TopK(lim)
        for s, q, o in xs:
            t.push(s, q, o)
        assert len(t) == n
        assert t.items() == sorted(xs, key=lambda x: (-x[0], x[1]))[:lim]
        t = bf.TopK(None)
        for s, q, o in xs:
            t.push(s, q, o)
        assert t.items() == sorted(xs, key=lambda x: (-x[0], x[1]))


def test_seen_key_is_stable_fingerprint():
    k = ("abc", ("x", "y"), (("hand:0", 3),), ("m1True",))
    assert bf.seen_key(k) == bf.seen_key(tuple(k)) and isinstance(bf.seen_key(k), bytes) and len(bf.seen_key(k)) == 16
    assert bf.seen_key(k) != bf.seen_key(k[:3] + (("m1False",),))


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _log(e):
    return None if e is None else [(x.get("p"), x.get("kind"), tuple(x.get("keys", ()))) for x in e.log]


def _start(rules, deck, sd, rust=False):
    opp, odeck = resistance(1)
    e = Engine.new_game(rules, [load_deck(f"data/decks/{deck}.yaml"), list(odeck)], sd, sd % 2)
    opp.setup(e)
    if rust:
        from dmsim.engine import rustcore
        e = rustcore.maybe_rust(e)
    return e, opp.policy


def _reach(rules, deck, ents, sd, compact, width, rust=False):
    old = bf.COMPACT_BEAM
    bf.COMPACT_BEAM = compact
    try:
        e, pol = _start(rules, deck, sd, rust)
        goal = G.WinGoal() if ents is None else G.entry_goals(ents)[1]
        alts: list = []
        best: list = []
        r = reach_target(e, {}, 0, width=width, max_turn=global_turns(4), goal=goal, opp_policy=pol, settled=True,
                         collect=8 if ents else 0, alts_out=alts, best_out=best)
        return (r.reached, r.nodes, r.turn, r.best_fraction, _log(r.engine), [_log(a) for a in alts],
                [(s, _log(b)) for s, b in best]), type(e).__name__
    finally:
        bf.COMPACT_BEAM = old


@pytest.mark.parametrize("deck,ents,sd", [
    ("saga_user_v1", ["auto/saga_user_v1_m", "saga"], 101),     # M に届く局（collect で複数の到達局面）
    ("saga_user_v1", None, 102),                                   # 勝ちを直接目標（届かずに層を最後まで回す）
    ("jashin_abyss_user1", ["auto/jashin_part_a_w1", "auto/jashin_part_a_w2"], 103),
])
def test_reach_target_same_with_compact_beam(rules, deck, ents, sd):
    a, _ = _reach(rules, deck, ents, sd, False, 40)
    b, _ = _reach(rules, deck, ents, sd, True, 40)
    assert a == b


def test_reach_target_same_with_reserve(rules):
    """予約枠（reserve）は全部の子を持つ道を通る。結果は従来と同じ。"""
    out = []
    for compact in (False, True):
        bf.COMPACT_BEAM = compact
        try:
            e, pol = _start(rules, "saga_user_v1", 104)
            r = reach_target(e, {"mana": {"*": 4}}, 0, width=12, max_turn=global_turns(4), opp_policy=pol, reserve=4, reserve_target={"hand": {"*": 6}})
            out.append((r.reached, r.nodes, r.turn, _log(r.engine)))
        finally:
            bf.COMPACT_BEAM = True
    assert out[0] == out[1]


def test_bestfirst_beam_same_with_compact_beam(rules):
    out = []
    for compact in (False, True):
        bf.COMPACT_BEAM = compact
        try:
            e, pol = _start(rules, "saga_user_v1", 105)
            r = bf.beam(e, 0, width=15, max_depth=40, opp_policy=pol, max_turn=global_turns(3))
            out.append((r.won, r.nodes, r.log_len, _log(r.engine)))
        finally:
            bf.COMPACT_BEAM = True
    assert out[0] == out[1]


def test_reach_target_same_on_rust_engine(rules):
    """Rust で進める局でも同じ（読み取り用の写しを手放しても、次に読む時に作り直すだけ）。"""
    from dmsim.engine import rustcore
    if not rustcore.enabled():
        pytest.skip("Rust エンジンが使えない環境")
    a, ta = _reach(rules, "saga_user_v1", None, 102, False, 30, rust=True)
    b, tb = _reach(rules, "saga_user_v1", None, 102, True, 30, rust=True)
    assert ta == tb == "RustEngine" and a == b
    p, _ = _reach(rules, "saga_user_v1", None, 102, True, 30, rust=False)
    assert p == b     # Python で進めた時とも同じ
