"""登録簿の手順を探索の1手として使う口（dmsim.search.macro）。"""
import os

import pytest

from dmsim.search import macro
from dmsim.search.turn import TurnSearch


@pytest.fixture(scope="module")
def full_rules():
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        return load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old


def _entry(rules, name, seed):
    from dmsim.engine import scenario
    from dmsim.eval import loop_entry as le
    from dmsim.eval.ruler_control import _deck, _entry_spec, vary
    ls = le.load(name)
    e = scenario.build(rules, _entry_spec(vary(rules, ls, seed), _deck(ls), seed), first_player=0)
    e.advance()
    return e


def test_on_by_default_and_switch(monkeypatch):
    monkeypatch.delenv("DMSIM_REGISTRY_MACRO", raising=False)
    macro.enable(None)
    assert macro.enabled() and macro.active()            # 既定有効（設計書 §19）
    monkeypatch.setenv("DMSIM_REGISTRY_MACRO", "0")
    assert not macro.enabled() and macro.active() == []


def test_ruler_measures_without_macros(full_rules, monkeypatch):
    """物差し（陽性対照・登録簿の検証）は登録簿の手を使わずに測る。"""
    from dmsim.eval import loop_entry as le, ruler_control as rc
    seen = []
    orig = macro.active
    monkeypatch.setattr(macro, "active", lambda: seen.append(macro.enabled()) or orig())
    monkeypatch.delenv("DMSIM_REGISTRY_MACRO", raising=False)
    macro.enable(None)
    rc.run_one(full_rules, le.load("saga"), 1, budget=20)
    assert seen and not any(seen)
    assert macro.enabled()                                  # 終わったら元に戻る


def test_registry_macros_load():
    ms = macro.load()
    ids = {m.id for m in ms}
    assert {"saga", "akashic"} <= ids and "drill_lock" not in ids      # holdout は照会に出ない
    assert all(m.steps and m.preds and m.core for m in ms)




