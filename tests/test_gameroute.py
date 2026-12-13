from dmsim.discovery import gameroute as G
from dmsim.base.loopspec import Pred


class _LS:
    name = "e"
    minimal = [Pred(owner=0, match={"name": "A"}, n=1, zone="bz"), Pred(owner=0, match={"name": "B"}, n=2, zone="graveyard"), Pred(owner=1, match={"name": "X"}, zone="bz")]


def test_parts_of_skips_opponent_and_dups():
    assert G.parts_of(_LS) == ["A", "B"]


def test_route_from_games_quorum_and_entry():
    snaps = [{1: {}, 2: {("A", "bz"): 1}, 3: {("A", "bz"): 1, ("B", "graveyard"): 2}},
             {2: {("A", "bz"): 1}, 3: {("A", "bz"): 1, ("B", "graveyard"): 2}},
             {2: {}, 3: {("A", "bz"): 1}}]
    r = G.route_from_games(None, [None] * 3, _LS, "n", entry="E", snaps_list=snaps)
    assert [s["name"][:2] for s in r["stages"][:-1]] == ["2タ", "3タ"]
    assert {(p["match"]["name"], p["zone"], p["n"]) for p in r["stages"][1]["all"]} == {("A", "bz", 1), ("B", "graveyard", 2)}
    assert r["stages"][-1]["entry"] == "E"
