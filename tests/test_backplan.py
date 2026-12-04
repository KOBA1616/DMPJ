import yaml
from dmsim.discovery import backplan as B


def test_goal_sources_without_registry():
    g = B.Goal.from_loop_board({"bz": {"a": 1, "b": 2}, "graveyard": ["c"], "hand": {"z": 1}})
    assert sorted((p.card, p.zone, p.n) for p in g.parts) == [("a", "bz", 1), ("b", "bz", 2), ("c", "graveyard", 1)]


def test_plan_finds_free_put_chain_for_jashin(rules):
    import json
    d = json.load(open("data/loops/entry/jashin_abyss.json", encoding="utf-8"))
    deck = sorted({x["match"]["name"] for x in d["minimal"]})
    if any(c not in rules.cards for c in deck):
        import pytest
        pytest.skip("変換済みカードがテスト環境(DMSIM_SKIP_CONVERTED)に無い")
    p = B.plan(rules, B.Goal.from_minimal(d["minimal"]), deck)
    assert p.turn is not None and p.turn <= 5
    assert any(o["kind"] == "chain" for o in p.chosen.values())   # 踏み倒しの鎖が選ばれる
    assert p.milestones()[-1]["turn"] == p.turn
