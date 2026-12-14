"""勝ち手順の自動短縮（dmsim/discovery/shorten.py）と診断（tools/diag_nowin.py）の軽い単体テスト。"""
import sys
from pathlib import Path

from dmsim.discovery import shorten as SH

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import diag_nowin as D  # noqa: E402


def test_shorten_drops_unneeded_steps(monkeypatch):
    # 実行器の代わりに「手 'k' を含めば勝つ」実行器を差し込み、不要な手だけが削られることを確かめる
    def fake(rules, ls, cert, script, sd, **kw):
        ok = ["k", ["a"]] in script
        return {"procedural": ok, "win_turn": 2 if ok else None}
    monkeypatch.setattr(SH.X, "execute", fake)
    script = [["x", ["1"]], ["k", ["a"]], ["y", ["2"]], ["z", ["3"]]]
    r = SH.shorten(None, None, {}, script, [1])
    assert r["script"] == [["k", ["a"]]] and r["after"] == 1


def test_classify_direct_and_script():
    assert D.classify({"cause": "no_win", "final": {"winner": None, "turns_left_at_m": 0}}, None).startswith("direct_no_time")
    assert D.classify({"cause": "opp", "final": {"winner": None, "script_left": [80]}}, 83) == "script_stalled_early(<35%)"
    assert D.classify({"cause": "no_reach"}, None) == "no_reach"
