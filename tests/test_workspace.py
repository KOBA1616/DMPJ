"""ルール読み込みの窓口 base/workspace（手順6）。"""
import ast
from pathlib import Path

from dmsim.base.workspace import Workspace, load_rules
from dmsim.cards import defs


def test_load_rules_is_same_as_defs():
    assert load_rules.__module__ == "dmsim.base.workspace"
    assert set(load_rules().cards) == set(defs.load_rules().cards)


def test_workspace_dict_and_attr():
    w = Workspace()
    w["rules"] = 1
    assert w.rules == 1
    w.rules = 2
    assert w["rules"] == 2


def test_measure_W_is_workspace():
    from dmsim.eval import measure
    assert isinstance(measure.W, Workspace)


def test_no_direct_defs_load_rules_imports():
    """呼び出し側は defs.load_rules を直に import しない（窓口 base.workspace を使う）。"""
    root = Path(__file__).resolve().parent.parent
    bad = []
    for d in ("dmsim", "tools", "tests"):
        for p in (root / d).rglob("*.py"):
            if p.name == "test_workspace.py" or "cards" in p.relative_to(root).parts[:2]:
                continue
            for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if isinstance(n, ast.ImportFrom) and (n.module or "").endswith(("cards.defs", "dmsim.defs")) \
                        and any(a.name == "load_rules" for a in n.names):
                    bad.append(str(p.relative_to(root)))
    assert not bad, bad
