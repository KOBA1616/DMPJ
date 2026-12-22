"""周のまとめ手（search/lapmove.py・eval/lapbook.py）: 周の発見、山札を見ないこと、M' の確率、既定オフ。"""
import json
import random
from pathlib import Path

import pytest

from _conv_cache import full_rules
from dmsim.belief import determinize
from dmsim.engine.view import inject_state, state_of
from dmsim.eval import executor as X
from dmsim.eval import lapbook as LB
from dmsim.eval import loop_entry as L
from dmsim.search import lapmove as LM

ENTRY = "auto/saga_user_v1_m"
BOOK = Path(__file__).resolve().parents[1] / "data/loops/lapbook/saga_user_v1_m.json"


@pytest.fixture(scope="module")
def start():
    rules = full_rules()
    e, _deck, opp = X.build_start(rules, L.load(ENTRY), 1, 1)
    LM.own_decision(e, 0, opp.policy)
    return e, opp


def test_discover_finds_draw_discard_lap(start):
    """入口の盤面から、引いて捨てて M に戻る周が、手書きなしで見つかる（1周で山札1枚、手札の札は決め打ちしない）。"""
    e, opp = start
    mv = LM.dedupe(LM.discover(e, 0, opp.policy, 1500))
    assert any(m.deck_cost == 1 and any(LM.WILD_HAND in k for _s, k in m.steps) for m in mv)


def test_agent_ignores_true_hidden_cards(start):
    """見えない札の並びだけが違う2局面で、道・目標・最初に送る札が同じ（真の山札を読まない）。"""
    e, opp = start
    book = LB.load_file(BOOK)[0]
    outs = []
    for sd in (11, 22):
        x = e.clone()
        inject_state(x, determinize(state_of(e), 0, sd))
        a = LM.LapAgent(0, book.moves, book.goals, opp.policy, seed=5)
        path, mv = a.path_to_start(x)
        outs.append((path, mv, a.target(x, a.draws_left(x, mv))))
    assert outs[0] == outs[1]


def test_laps_reach_win_board(start):
    """基準の盤面から、周を回して M' に着く（真の山札は見ない）。山札は下限より減らない。"""
    e, opp = start
    book = LB.load_file(BOOK)[0]
    met = 0
    for sd in range(3):
        x = e.clone()
        inject_state(x, determinize(state_of(e), 0, 100 + sd))
        a = LM.LapAgent(0, book.moves, book.goals, opp.policy, seed=sd)
        r = a.advance_to_win(x)
        assert r in ("won", "off", "stopped") and a.stats.laps >= 5
        met += a.stats.mprime > 0
    assert met >= 2


def test_prob_uses_pool(start):
    e, _opp = start
    s = state_of(e)
    have = LM.names_in(e, "hand", 0)[0]
    deck = LM.names_in(e, "deck", 0)
    want = next(c for c in deck if c not in LM.names_in(e, "hand", 0))
    assert LM.WinBoard(hand=((have, 1),)).prob(e, 0, 0) == 1.0
    g = LM.WinBoard(hand=((want, 1),))
    ps = [g.prob(e, 0, n) for n in (0, 1, 5, len(deck))]
    assert ps[0] == 0.0 and ps == sorted(ps) and 0 < ps[1] < ps[-1] <= 1.0
    assert ps[1] == pytest.approx(LM.pools(s, 0)[0].prob_at_least([want], 1))


def test_book_roundtrip_and_search_layer_needs_book():
    b = LB.load_file(BOOK)[0]
    assert b.moves and b.goals and LB.load(b.dump()).dump() == b.dump()
    from dmsim.search.api import FairTurnSearch
    assert FairTurnSearch(0).laps is None and FairTurnSearch(0)._lap_agent() is None


def test_default_uses_book_only_for_matching_entries(rules):
    from dmsim.cards.decks import load_deck
    from dmsim.eval import api, loop_entry as L
    spec = lambda *ns: {n: json.loads(L.load(n).to_json()) for n in ns}   # noqa: E731
    deck = load_deck("data/decks/saga_user_v1.yaml")
    got = LB.resolve("auto", rules.cards, deck, spec("auto/saga_user_v1_m", "saga"))
    assert {k: b.entry for k, b in got.items()} == {"auto/saga_user_v1_m": "auto/saga_user_v1_m", "saga": "auto/saga_user_v1_m"}
    assert LB.resolve("off", rules.cards, deck, spec("saga")) == {} == LB.resolve(None, rules.cards, deck, spec("saga"))
    # M' を作れなかった入口は、似た札のデッキでも従来の方式のまま（M' が札の名前を持たない本は、同じ入口だけで使う）
    for d in ("jashin_abyss_user1", "jashin_abyss_user2"):
        assert LB.resolve("auto", rules.cards, load_deck(f"data/decks/{d}.yaml"), spec("auto/jashin_part_a", "auto/jashin_part_a_w1", "auto/jashin_part_a_w2")) == {}
    # 札が足りないデッキでは使わない
    assert LB.resolve("auto", rules.cards, [c for c in deck if c != "dm22ex1-007"], spec("saga")) == {}
    assert api.KillSettings().kwargs()["laps"] == "auto"


def test_basis_changes_only_when_book_is_used(rules):
    from dmsim.cards.decks import load_deck
    from dmsim.eval import api
    h = lambda d, e, **kw: api.measure_kill(rules, load_deck(f"data/decks/{d}.yaml"), [e], [300], info="fair", count_only=True, **kw)["basis_hash"]   # noqa: E731
    assert h("saga_user_v1", "saga") != h("saga_user_v1", "saga", laps="off")
    assert h("jashin_abyss_user1", "auto/jashin_part_a_w1") == h("jashin_abyss_user1", "auto/jashin_part_a_w1", laps="off")


def test_merge_drops_unreliable_goal():
    lucky, real = LM.WinBoard(hand=(("A", 1),)), LM.WinBoard(hand=(("A", 1), ("B", 1)))
    pt = lambda h, w: {"hand": h, "graveyard": [], "creatures": 0, "deck": 1, "untapped": 0, "won": w}   # noqa: E731
    out = LB.merge([lucky, real], [pt(["A"], False)] * 3 + [pt(["A", "B"], True)] * 2)
    assert [g.hand for g in out] == [real.hand]


def test_random_discard_is_reproducible(start):
    e, opp = start
    book = LB.load_file(BOOK)[0]
    logs = []
    for _ in range(2):
        a = LM.LapAgent(0, book.moves, [], opp.policy, seed=3, rnd_discard=random.Random(3))
        x = e.clone()
        path, mv = a.path_to_start(x)
        for keys in path:
            LM.own_decision(x, 0, opp.policy)
            x.answer_by_keys(list(keys))
        a.max_laps = 4
        a.run_laps(x, mv)
        logs.append([(d["kind"], tuple(d["keys"])) for d in x.log])
    assert logs[0] == logs[1]


def test_spare_order_does_not_read_shields(start):
    """裏向きの盾を選ぶ決定では、中身（M' に要る札か）で並びが変わらない。"""
    e, opp = start
    s = state_of(e)
    ids = s.zones["shield"][0]
    goal = LM.WinBoard(graveyard=((s.cards[ids[0]].defn, 1),))
    a = LM.LapAgent(0, [], [goal], opp.policy)
    d = {"options": [{"cid": c, "key": "shield"} for c in ids]}
    assert a._spare_order(e, d, goal) == list(range(len(ids)))
