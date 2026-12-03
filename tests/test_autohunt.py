"""発見の自動実行: 対局→監視→記録の配線（重い探索は run を差し替える）。"""
import json

from dmsim.discovery import autohunt as AH


def _deck(rules, tmp_path):
    ids = [k for k in rules.cards if k.startswith("dm01-")][:10]
    f = tmp_path / "d.yaml"
    f.write_text(json.dumps({"deck": (ids * 5)[:40]}), encoding="utf-8")   # JSON は YAML の部分集合
    return str(f)


def test_run_hunt_records(rules, tmp_path):
    calls = []
    cfg = {**AH.DEFAULTS, "decks": [_deck(rules, tmp_path)], "games_per_deck": 2, "seconds": 600}
    s = AH.run_hunt(rules, cfg, out_dir=tmp_path, path=tmp_path / "none.yaml",
                    run=lambda r, c, **k: calls.append(c["id"]) or {"id": c["id"], "stage": "none"}, log=lambda *_: None)
    assert s["games"] == 2 and s["errors"] == 0
    rows = [json.loads(x) for x in (tmp_path / "hunt_runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2 and all("deck" in r for r in rows)
    assert json.loads((tmp_path / "hunt_latest.json").read_text(encoding="utf-8"))["games"] == 2


def test_budget_stops(rules, tmp_path):
    t = iter(range(0, 1000, 100))
    cfg = {**AH.DEFAULTS, "decks": [_deck(rules, tmp_path)], "games_per_deck": 5, "seconds": 150}
    s = AH.run_hunt(rules, cfg, out_dir=tmp_path, path=tmp_path / "none.yaml", run=lambda *a, **k: {"stage": "none"}, log=lambda *_: None,
                    clock=lambda: next(t))
    assert s["games"] < 5
