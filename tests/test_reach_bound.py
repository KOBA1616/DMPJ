"""到達の上限の測定（eval/reach_bound）と、新リスト用に変換した2枚。"""
import pytest
from _conv_cache import full_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval import reach_bound as RB


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_converted_cards_load(rules):
    r = rules
    assert r.cards["dm23rp4-017"].cost == 6 and "s_trigger" in r.cards["dm23rp4-017"].keywords
    assert r.cards["dm25ex2-045"].cost == 5 and "field" in r.cards["dm25ex2-045"].types


def test_fill_decks_are_40_cards():
    for n in ("a", "b"):
        assert len(load_deck(f"data/decks/jashin_abyss_fill_{n}.yaml")) == 40


def test_own_turn():
    assert (RB.own_turn(1, True), RB.own_turn(7, True), RB.own_turn(2, False), RB.own_turn(8, False)) == (1, 4, 1, 4)


def test_goal_at_start_not_met_and_fraction_low(rules):
    r = rules
    ls = L.load("auto/jashin_ore_deckout")
    e = Engine.new_game(r, [load_deck("data/decks/jashin_abyss_fill_b.yaml"), ["T001"] * 40], 1, 0)
    g = RB.MinimalGoal(ls, fill_any=True)
    assert not g.met(e) and 0 <= g.fraction(e) < 0.5
