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
    cfg = {**AH.DEFAULTS, "decks": [_deck(rules, tmp_path)], "games_per_deck": 2, "seconds": 600, "policy": "random"}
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


def test_policies_and_date_seed(rules, tmp_path):
    cfg = {**AH.DEFAULTS, "policy": "mix", "search_ratio": 0.5}
    assert {AH.pick_policy(cfg, s) for s in range(40)} == {"random", "search"}
    assert AH.pick_policy({**cfg, "policy": "random"}, 1) == "random"
    f = tmp_path / "c.yaml"
    f.write_text("decks: auto\nseed: date\n", encoding="utf-8")
    c = AH.load_config(f)
    assert isinstance(c["seed"], int) and c["seed"] > 20260000 and isinstance(c["decks"], list)


def test_search_policy_game(rules, tmp_path):
    ids = [k for k in rules.cards if k.startswith("dm01-")][:8]
    deck = (ids * 5)[:40]
    cfg = {**AH.DEFAULTS, "policy": "search", "max_turn": 2, "budget": 30, "n_det": 2}
    g = AH.play_one(rules, deck, deck, 1, seen=set(), cfg=cfg, path=tmp_path / "n.yaml", run=lambda *a, **k: {"stage": "none"})
    assert g["policy"] == "search"


def test_regression_check_empty(rules, tmp_path):
    import yaml
    p = tmp_path / "reg.yaml"
    p.write_text(yaml.safe_dump({"entries": [{"id": "x", "name": "x"}], "rejected": []}), encoding="utf-8")
    assert AH.regression_check(rules, p) == {"x": {"skipped": "no_certificate"}}


def test_killrate_pairs_and_run(rules, tmp_path):
    from dmsim.discovery import killrate as KR
    d = {"a": ["dm23ex2-009"] * 4 + ["dm23bd7-035"] * 4 + ["x"] * 32, "b": ["x"] * 40}
    assert KR.pairs(["akashic"], d) == [("akashic", "a")]   # 部品を持つデッキだけが対象

    def fake(r, e, deck, seeds, **k):
        if deck[0] == "boom":
            raise RuntimeError("x")
        return {"entry": e, "kill_estimate": 0.2, "entry_reach": 0.5, "finish_within": 0.4, "meets_target": True}, {"rate": 1}
    out = KR.run_killrate(rules, ["akashic"], d, measure=fake, log=lambda *_: None)
    assert out["measured"] == 1 and out["meets_target"] and out["best"]["deck"] == "a"
    out = KR.run_killrate(rules, ["akashic"], {"a": ["boom"] + d["a"][1:]}, measure=fake, log=lambda *_: None)
    assert out["errors"] == 1 and not out["meets_target"]


def test_discover_decks_excludes_fill():
    assert not any("fill" in d for d in AH.discover_decks(exclude=["*fill*"]))
