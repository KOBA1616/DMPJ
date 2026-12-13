import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import audit_entries as A


def test_audit_runs_and_no_missing_files():
    rep = A.audit()
    assert rep["n"] > 0
    assert not [m for _, m in rep["problems"] if "ファイルが無い" in m or "読めない" in m]


def test_harden_with_hand_adds_pred():
    from dmsim.base.loopspec import LoopSpec, Pred
    from dmsim.discovery.harden import _with_hand
    ls = LoopSpec(name="x", kind="deterministic", minimal=[Pred(0, {"name": "a"}, 1, ">=", zone="hand")])
    out = _with_hand(ls, ["a", "b"])
    assert {(p.match["name"], p.n) for p in out.minimal} == {("a", 2), ("b", 1)}


def test_audit_reports_missing_key_and_killrate_skips_missing():
    rep = A.audit()
    assert "missing" in rep
    from dmsim.discovery import killrate as K
    for n in K.auto_entries():
        assert (A.ENTRY_DIR / f"{n}.json").exists()
