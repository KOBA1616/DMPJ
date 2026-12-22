"""到達探索のビームを Rust で回しても（DMSIM_RUST_BEAM=1）、Python のビームと手・点数・ノード数・到達が同じか。
見えない札（真の山札・盾の中身と並び）を手の選択に使っていないこと、探索が元の局面を変えないことも確かめる。"""
import json

import pytest

from dmsim.base.workspace import load_rules
from dmsim.belief import pools
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine, rustcore
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import make_goal
from dmsim.search import reachsearch as RS
from dmsim.search.abreach import _chance_branches, fair_reach

needs_rust = pytest.mark.skipif(not rustcore.available(), reason="dmcore 未ビルド")
CASES = [("saga_user_v1", "auto/saga_user_v1_m"), ("jashin_abyss_user1", "auto/jashin_part_a_w1"), ("jashin_abyss_user2", "auto/jashin_part_a_w1")]


@pytest.fixture(scope="module")
def r():
    import os
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)   # 実デッキの札は変換済みの定義にある
    try:
        return load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old


def _game(r, deck, seed):
    e = Engine.new_game(r, [load_deck(f"data/decks/{deck}.yaml"), ["T001"] * 40], seed, seed % 2)
    e.advance()
    return e


def _goal(entry):
    return make_goal(L.load(entry), 8, fill_any=True)


def _mode(monkeypatch, rust: bool, beam: bool):
    monkeypatch.setenv("DMSIM_RUST", "1" if rust else "0")
    monkeypatch.setenv("DMSIM_RUST_BEAM", "1" if beam else "0")


def _keys(e):
    return [x["keys"] for x in e.log]


def _twin(e, me=0):
    """見えない札の中身だけを逆順に入れ替えた複製（観測は同じ）。"""
    f = e.clone()
    for pool in pools(f.s, me).values():
        cids = list(pool.slots)
        for c, d in zip(cids, [f.s.cards[c].defn for c in cids][::-1]):
            f.s.mut_card(c).defn = d
    return f


@needs_rust
@pytest.mark.parametrize("deck,entry", CASES)
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_beam_matches_python(monkeypatch, r, deck, entry, seed):
    from dmsim.search import rust_beam
    out = []
    used = []
    real = rust_beam.reach
    monkeypatch.setattr(rust_beam, "reach", lambda *a: (used.append(real(*a)), used[-1])[1])
    for beam in (False, True):
        _mode(monkeypatch, True, beam)
        best: list = []
        x = RS.reach_target(_game(r, deck, seed), {}, 0, width=20, max_turn=4, goal=_goal(entry), best_out=best)
        out.append((x.reached, x.nodes, x.turn, x.best_fraction, best[0][0], best[0][1].s.digest(), _keys(best[0][1])))
    assert out[0] == out[1]
    assert used[0] is None and used[1] is not None    # 2回目は本当に Rust の中で回った


@needs_rust
@pytest.mark.parametrize("deck,entry", CASES)
def test_fair_reach_matches_python(monkeypatch, r, deck, entry):
    out = []
    for rust, beam in ((True, False), (True, True)):
        _mode(monkeypatch, rust, beam)
        x = fair_reach(_game(r, deck, 5), _goal(entry), "beam", width=12, max_turn=6, seed=5)
        out.append((x["reached"], x["turn"], x["nodes"], _keys(x.get("engine") or x.get("last"))))
    assert out[0] == out[1]


@pytest.mark.parametrize("beam", [pytest.param(True, marks=needs_rust), False])
@pytest.mark.parametrize("deck,entry", CASES)
def test_choice_ignores_hidden_cards(monkeypatch, r, deck, entry, beam):
    """見えない札の中身だけが違う2局面から、最初の自分の手・ノード数が同じ。"""
    _mode(monkeypatch, beam, beam)
    a = _game(r, deck, 6)
    b = _twin(a)
    assert [c.defn for c in a.s.cards] != [c.defn for c in b.s.cards]
    assert _chance_branches(a, 0, 3) == _chance_branches(b, 0, 3)
    first = []
    for e in (a, b):
        x = fair_reach(e, _goal(entry), "beam", width=8, max_turn=1, seed=3)
        first.append(next(l["keys"] for l in (x.get("engine") or x.get("last")).log if l["p"] == 0))
    assert first[0] == first[1]


@pytest.mark.parametrize("beam", [pytest.param(True, marks=needs_rust), False])
def test_search_leaves_true_state(monkeypatch, r, beam):
    """探索の複製の中で山札を切り直しても、元の局面（山札の並びを含む全部）は変わらない。"""
    _mode(monkeypatch, beam, beam)
    e = _game(r, "saga_user_v1", 7)
    before = e.s.to_json()
    for z in ("deck", "shield"):
        if type(e) is Engine:       # Rust を使わない時: 複製の側の切り直しが、共有している元の並びに届かない
            e.clone()._shuffle(0, z)
    RS.reach_target(e, {}, 0, width=8, max_turn=4, goal=_goal("auto/saga_user_v1_m"), best_out=[])
    assert json.loads(e.s.to_json()) == json.loads(before)
