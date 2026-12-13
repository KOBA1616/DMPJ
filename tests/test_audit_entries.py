import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import audit_entries as A


def test_audit_runs_and_no_missing_files():
    rep = A.audit()
    assert rep["n"] > 0
    assert not [m for _, m in rep["problems"] if "ファイルが無い" in m or "読めない" in m]
