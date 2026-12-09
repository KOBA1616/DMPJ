"""12/07 日次実行のエラー7件の回帰（山札に無い穴埋め札・山札に収まらない盤面・相手の選択への既定の答え）。"""
from dmsim.discovery import autohunt as AH
from dmsim.discovery.pipeline import _fit_to_deck
from dmsim.search.compose import _legal, _opp_default


def test_fit_board_drops_cards_not_in_deck():
    deck = ["a"] * 4 + ["b"] * 36
    c = {"id": "x", "bz": ["a", "T001"], "graveyard": ["b"], "hand": [], "mana": 5, "core": [{"id": "a"}, {"id": "T001"}]}
    f = AH.fit_board(c, deck)
    assert f["bz"] == ["a"] and [x["id"] for x in f["core"]] == ["a"]


def test_fit_board_none_when_not_fitting():
    deck = ["a"] * 40
    assert AH.fit_board({"bz": ["a"], "graveyard": ["a"] * 30, "hand": [], "mana": 5}, deck) is None
    assert AH.fit_board({"bz": ["z"], "graveyard": [], "hand": []}, deck) is None


def test_fit_to_deck_substitutes_spare():
    deck = ["a"] * 4 + ["b"] * 36
    out = _fit_to_deck({"bz": ["a"], "graveyard": ["T001", "T001"], "hand": []}, deck, {"a"})
    assert out["graveyard"] == ["b", "b"] and out["bz"] == ["a"]


def test_opp_default_is_always_legal():
    for mn, mx, n in [(1, 1, 3), (0, 0, 0), (0, 0, 2), (2, 2, 2), (0, 3, 3)]:
        d = {"min": mn, "max": mx, "options": [{"key": str(i)} for i in range(n)]}
        assert _legal(d, _opp_default(d)), (mn, mx, n)
