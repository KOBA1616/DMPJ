import random, sys
import pytest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from dmsim.base.workspace import load_rules as full_rules
import auto_deck_through as A
from dmsim.discovery import autodeck as AD, basebuild as B
from dmsim.eval import loop_entry as L


def test_designs_and_neighbors_legal():
    rules = full_rules(); ls = L.load("auto/jashin_part_a_w1"); raw = B._raw_cards(rules)
    try:
        designs = AD.design_decks(rules, ls, raw=raw)
    except KeyError:
        pytest.skip('カードデータ無し')
    assert designs
    d = next(iter(designs.values()))
    assert A.legal(rules, d)
    for n in A.neighbors(rules, d, ls, raw, random.Random(0), 3):
        assert A.legal(rules, n) and n != d
