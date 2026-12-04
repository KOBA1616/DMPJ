"""発見側の出力 → 候補 dict の取り込み（札の ID は書かず、入力の行から組み立てる）。"""
import pytest
from dmsim.base.workspace import load_rules
from dmsim.discovery import intake as I


def test_cards_of_shapes():
    assert I.cards_of({"cards": ["a", "b", "a"]}) == ["a", "b"]
    assert I.cards_of({"a": "x", "b": "y"}) == ["x", "y"]
    assert I.cards_of({"base": ["p", "q"], "win": "w"}) == ["p", "q", "w"]


@pytest.mark.slow
def test_candidate_of_zones(monkeypatch):
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    rules = load_rules(only_approved=False)
    ids = ["dm25sd1-001", "dm20-013"]
    c = I.candidate_of(rules, {"cards": ids, "names": ["a", "b"]})
    assert c["id"].startswith("auto_") and [x["id"] for x in c["core"]] == ids
    assert set(c["bz"]) | set(c["hand"]) >= set(ids)
    d = I.candidate_of(rules, {"cards": ids}, layout="double")
    assert d["id"].endswith("_double")
    assert I.cand_id(ids) == I.cand_id(list(reversed(ids)))


def test_win_cores_empty_without_zone_deltas(monkeypatch):
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    from dmsim.discovery.stage2 import win_cores
    rules = load_rules(only_approved=False)
    assert win_cores(rules, [{"id": "dm25sd1-001"}], {"kind": "infinite"}) == []
