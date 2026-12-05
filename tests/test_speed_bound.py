"""速さの上限の静的な見積もり（eval.speed_bound）。既知コンボでの値と、読めない軽減は不明になること。"""
import json

from dmsim.eval import speed_bound as S


def _rules():
    import os
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        return load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old




def test_feasible_packing():
    assert S._feasible([3, 2], 3) and not S._feasible([3, 3], 3) and S._feasible([3, 3], 4)
