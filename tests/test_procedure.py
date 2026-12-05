"""登録前の候補で手順実行器を動かす（discovery/procedure.py）。登録簿にも data/ にも書かない。"""
import pytest
from dmsim.base.workspace import load_rules
from dmsim.discovery import procedure as PR


@pytest.mark.slow
def test_measure_candidate_saga_unregistered(tmp_path, monkeypatch):
    monkeypatch.delenv("DMSIM_SKIP_CONVERTED", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("dmsim.cards.decks.REPO", tmp_path)
    rules = load_rules(only_approved=False)
    saga, iz, tk = "dm22ex2-021", "dm22ex1-025", "dmrp03-036"
    cand = dict(id="t_saga_proc", name="サガ", core=[{"id": saga}, {"id": iz}, {"id": tk}], graveyard=[saga, iz, tk], hand=[saga], mana=4)
    rep = PR.measure_candidate(rules, cand, [1, 2], ref_seeds=[1], max_turn=4)
    assert rep["stage"] == "certified" and rep["procedure"] is not None
    assert rep["procedure"]["games"] == 2 and "rate" in rep["procedure"]


def test_measure_candidate_no_certificate(monkeypatch):
    monkeypatch.setattr(PR.P, "run_candidate", lambda *a, **k: {"stage": "none", "certificate": None})
    assert PR.measure_candidate(None, {"id": "x"}, [1])["procedure"] is None
