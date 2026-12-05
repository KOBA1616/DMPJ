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


def test_measure_candidate_reuses_existing_certificate(monkeypatch):
    """証明書（引数または登録簿の同じ id）があれば run_candidate を回さず手順実行だけ測る。"""
    called = {}
    monkeypatch.setattr(PR, "tutors_for", lambda *a, **k: {})
    monkeypatch.setattr(PR.P, "run_candidate", lambda *a, **k: (_ for _ in ()).throw(AssertionError("探索しない")))
    monkeypatch.setattr(PR.X, "measure_procedure", lambda rules, cid, seeds, **kw: called.update(kw, cid=cid) or {"rate": 1.0})
    cert = {"origin": "o", "moves": [["a"]]}
    rep = PR.measure_candidate(None, {"id": "x"}, [1], certificate=cert, entry_ls="LS")
    assert rep["stage"] == "reused" and called["cert"] is cert and called["entry_ls"] == "LS"


def test_reuse_looks_in_rejected_rows(monkeypatch):
    """段2で棄却された行(rejected)の証明書も手順実行の再利用に使う(登録簿の判定は変えない)。"""
    seen = {}
    monkeypatch.setattr(PR, "tutors_for", lambda *a, **k: {})
    monkeypatch.setattr(PR.registry, "get", lambda cid: None)
    monkeypatch.setattr(PR.registry, "load", lambda: {"entries": [], "rejected": [{"id": "x", "entry": "data/loops/entry/auto/x.json", "certificate": {"origin": "o", "moves": [["a"]]}}]})
    monkeypatch.setattr(PR.LE, "load", lambda name: seen.update(name=name) or "LS")
    monkeypatch.setattr(PR.X, "measure_procedure", lambda *a, **k: {"rate": 1.0})
    assert PR.measure_candidate(None, {"id": "x"}, [1])["stage"] == "reused" and seen["name"] == "auto/x"


def test_adapt_entry_to_deck_substitutes_missing_filler():
    from dmsim.eval import loop_entry as LE
    ls = LE.load("jashin_abyss")
    core = set(LE.core_ids(ls))
    deck = ["dm01-001"] * 4 + [c for c in core for _ in range(4)] + ["dm25rp4-066"] * 8   # dm01-090（穴埋め）は無い
    ls2 = PR.adapt_entry_to_deck(ls, deck)
    flat = [c for ids in ls2.source["board"]["p0"].values() for c in ids]
    assert "dm01-090" not in flat and core <= set(flat) and ls2.source["deck_list"] == deck


def test_tutors_for_picks_tutor_sources_from_enablers(monkeypatch):
    from dmsim.discovery import entryroute as ER
    from dmsim.eval import loop_entry as LE
    ls = LE.load("jashin_abyss")
    core = list(LE.core_ids(ls))
    fake = {c: ({"tutor": ["tutor_card"], "fill": ["x"]} if i == 0 else {"fill": ["x"]}) for i, c in enumerate(core)}
    monkeypatch.setattr(ER, "enablers", lambda rules, pool, targets, raw=None: fake)
    assert PR.tutors_for(None, ls, ["a", "b"]) == {core[0]: ["tutor_card"]}   # tutor の無い札は載せない


def test_executor_accepts_tutors():
    import inspect
    from dmsim.eval import executor as X
    assert "tutors" in inspect.signature(X.execute).parameters and "tutors" in inspect.signature(X.measure_procedure).parameters
