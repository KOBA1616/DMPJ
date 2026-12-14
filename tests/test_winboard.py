"""勝ち用 M'（dmsim/discovery/winboard.py）の軽い単体テスト。縮約の実測は重いので盤面の書き出しだけ確かめる。"""
from dmsim.base import workspace as W
from dmsim.discovery import winboard as WB
from dmsim.engine import scenario as sc


def test_snapshot_roundtrip():
    rules = W.load_rules()
    spec = {"p0": {"hand": ["dm01-080"], "graveyard": ["dm01-080", "dm01-080"]}, "filler": "T001"}
    assert WB.snapshot_spec(sc.build(rules, spec))["p0"] == spec["p0"]
