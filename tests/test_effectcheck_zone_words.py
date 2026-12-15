"""text_check は「出す」「捨てる」「引く」などの言い回しを移動先のゾーン語として数える（原文にゾーン名が無くても誤検出しない）。"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402

from dmsim.engine import effectcheck as ec  # noqa: E402


@pytest.mark.parametrize("cid", ["dm22ex2-021", "dm23rp4-017", "dm25sd1-010", "dm26ex1-018", "dm25ex2-045"])
def test_put_phrases_count_as_battle_zone(rules, cid):
    assert ec.text_check(rules, cid) == {"status": "ok", "problems": []}
