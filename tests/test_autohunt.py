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
    import itertools
    t = itertools.count(0, 100)
    cfg = {**AH.DEFAULTS, "decks": [_deck(rules, tmp_path)], "games_per_deck": 5, "seconds": 150, "certgap": False, "killrate": False, "rebuild": False}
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


def test_killrate_auto_entries_from_registry(tmp_path):
    from dmsim.discovery import killrate as KR
    from dmsim.base import registry
    p = tmp_path / "r.json"
    cert = {"moves": [1]}
    p.write_text(__import__("json").dumps({"entries": [{"id": "a", "entry": "data/loops/entry/akashic.json"}, {"id": "b", "entry": "data/loops/entry/x_v1.json"}],
                                           "rejected": [{"id": "c", "entry": "data/loops/entry/auto/c.json", "certificate": cert}, {"id": "d", "entry": "data/loops/entry/auto/d.json"}]}), encoding="utf-8")
    out = KR.auto_entries(p)
    assert set(out) == {"akashic", "auto/c"} and out["auto/c"] == cert and out["akashic"] is None   # _v1・証明書なしの棄却は除く


def test_killrate_order_pairs_thins_heavy_and_duplicates(monkeypatch):
    from dmsim.discovery import killrate as KR
    monkeypatch.setattr(KR, "parts_of", lambda e: {"same": 1} if e in ("a", "b") else {e: 1})
    prs = [("a", "d1"), ("b", "d1"), ("c", "d1"), ("e", "d1"), ("f", "d1")]
    cost = {"a": 1.0, "b": 1.0, "c": 10.0, "e": 10.0, "f": 10.0}
    todo, dropped = KR.order_pairs(prs, cost, max_search=1)
    assert todo == [("a", "d1"), ("c", "d1")]   # 重複(b)と探索2つ目以降(e,f)は間引く、安い順
    assert {e for e, _, _ in dropped} == {"b", "e", "f"}
    todo, dropped = KR.order_pairs(prs, cost, max_pairs=1)
    assert todo == [("a", "d1")] and ("c", "d1", "max_pairs") in dropped


def test_daily_killrate_compact():
    s = {"time": "2026-12-09T03:17:00+0900", "head": "abc", "killrate": {"target": 0.15, "measured": 1, "errors": 0, "best": None, "meets_target": False, "seconds": 5,
         "rows": [{"entry": "e", "deck": "d", "kill_estimate": 0.04}, {"entry": "e", "deck": "x", "skipped": "budget"}]}}
    d = AH.daily_killrate(s)
    assert d["date"] == "2026-12-09" and d["pairs"] == {"e|d": 0.04} and d["target"] == 0.15


def test_target_decks_first(tmp_path):
    from dmsim.discovery import autohunt as A
    p = tmp_path / "t.yaml"
    p.write_text("decks:\n  - {name: b, path: data/decks/b.yaml}\n", encoding="utf-8")
    assert A.target_first(["data/decks/a.yaml", "data/decks/b.yaml"], p) == ["data/decks/b.yaml", "data/decks/a.yaml"]
    assert A.target_first(["data/decks/a.yaml"], tmp_path / "none.yaml") == ["data/decks/a.yaml"]
    assert A.target_first([])[:3] == ["data/decks/saga_user_v1.yaml", "data/decks/jashin_abyss_user1.yaml", "data/decks/jashin_abyss_user2.yaml"]


def test_adopt_by_kill_uses_through_kill(tmp_path):
    from dmsim.eval.api import KillSummary
    (tmp_path / "data/loops/entry/auto").mkdir(parents=True)
    (tmp_path / "data/loops/entry/auto/c1.json").write_text("{}")
    calls = []
    def stub(rules, deck, entries, seeds, st, certs=None):
        calls.append((list(entries), st.target))
        k = 2 if entries else 0
        return KillSummary(n=8, reach=4, reach_rate=.5, kill=k, kill_rate=k / 8, kill_ci=(0, 1), best_finish="direct", causes={}, basis_hash="h"), {}
    rep = {"id": "c1", "stage": "certified"}
    a = AH.adopt_by_kill(None, ["x"] * 40, rep, {"adopt_games": 8}, root=tmp_path, measure=stub)
    assert a["adopted"] and a["via"] == "m" and calls == [(["auto/c1"], "m"), ([], "win")]
    b = AH.adopt_by_kill(None, ["x"] * 40, {"id": "c2", "stage": "none"}, {"adopt_games": 8}, root=tmp_path, measure=stub)
    assert not b["adopted"] and b["m"] is None and b["win"]["kill"] == 0


def test_adopt_by_kill_attack_candidate_needs_margin_over_baseline(tmp_path):
    from dmsim.eval.api import KillSummary
    def stub(rules, deck, entries, seeds, st, certs=None):
        k = 6 if "new" in deck else 2
        return KillSummary(n=16, reach=0, reach_rate=0, kill=k, kill_rate=k / 16, kill_ci=(0, 1), best_finish=None, causes={}, basis_hash="h"), {}
    base = ["x"] * 40
    a = AH.adopt_by_kill(None, base, {"id": "n", "stage": "none", "deck": ["new"] + base[1:]}, {"adopt_games": 16}, root=tmp_path, measure=stub)
    assert a["adopted"] and a["via"] == "win" and a["win_cand"]["kill"] == 6
    b = AH.adopt_by_kill(None, base, {"id": "n", "stage": "none", "deck": ["y"] + base[1:]}, {"adopt_games": 16}, root=tmp_path, measure=stub)
    assert not b["adopted"]


def test_boost_core_swaps_least_common_noncore():
    deck = ["a"] * 2 + ["b"] * 3 + ["c"] * 1 + ["d"] * 4
    out = AH.boost_core(deck, ["a"])
    assert len(out) == len(deck) and out.count("a") == 4 and out.count("c") == 0 and out.count("d") == 4 and AH.boost_core(deck, ["d"]) == deck


def test_autodeck_through_pending_groups_and_save(tmp_path):
    from dmsim.discovery import autodeck_through as AT
    (tmp_path / "through_auto_x_draw.yaml").write_text("deck: []\n")
    g = AT.pending_groups(["auto/x", "auto/y", "z_v1", "auto/adopted"], tmp_path, [], first=["auto/adopted"], limit=2)
    assert g == [["auto/adopted"], ["auto/y"]]
    row = {"entries": ["auto/y"], "design": "draw", "trail": ["draw"], "deck": ["a"] * 40, "cheat": {"kill_rate": 0.1}}
    assert AT.save_row(row, tmp_path).name == "through_auto_y_draw.yaml"
    assert AT.pending_groups(["auto/y"], tmp_path, []) == []


def test_adopt_by_kill_records_both_bases(tmp_path):
    from dmsim.eval.api import KillSummary
    (tmp_path / "data/loops/entry/auto").mkdir(parents=True)
    (tmp_path / "data/loops/entry/auto/c1.json").write_text("{}")
    def stub(rules, deck, entries, seeds, st, certs=None):
        k = (0 if st.info == "fair" else 3) if entries else 0
        return KillSummary(n=8, reach=4, reach_rate=.5, kill=k, kill_rate=k / 8, kill_ci=(0, 1), best_finish="direct", causes={}, basis_hash="h"), {}
    rep = {"id": "c1", "stage": "certified"}
    cfg = {"adopt_games": 8, "adopt_fair": True}
    a = AH.adopt_by_kill(None, ["x"] * 40, rep, cfg, root=tmp_path, measure=stub)
    assert a["adopted_cheat"] and not a["adopted_fair"] and a["adopted"] and a["fair"]["kill"] == 0
    f = AH.adopt_by_kill(None, ["x"] * 40, rep, {**cfg, "adopt_basis": "fair"}, root=tmp_path, measure=stub)
    assert not f["adopted"] and f["adopted_cheat"]
    assert AH.adopt_by_kill(None, ["x"] * 40, rep, {**cfg, "adopt_basis": "both"}, root=tmp_path, measure=stub)["adopted"] is False


def test_compare_objectives_and_pending_per_objective(tmp_path):
    from dmsim.discovery import autodeck_through as AT
    c = {"kill": 3, "n": 10}
    rows = [{"entries": ["e"], "objective": "cheat", "design": "draw", "trail": ["draw"], "deck": ["a"] * 40, "cheat": c, "fair": {"kill": 0, "n": 10}},
            {"entries": ["e"], "objective": "fair", "design": "base", "trail": ["base"], "deck": ["b"] * 40, "cheat": {"kill": 1, "n": 10}, "fair": {"kill": 1, "n": 10}}]
    cmp = AT.compare_objectives(rows)
    assert cmp[0]["same_deck"] is False and cmp[0]["fair"]["fair"] == "1/10" and cmp[0]["cheat"]["fair"] == "0/10"
    assert AT.pending_groups(["e"], tmp_path, rows, objective="cheat") == [] and AT.pending_groups(["e"], tmp_path, rows[:1], objective="fair") == [["e"]]


def test_autohunt_load_deck_accepts_cards_count_form(tmp_path):
    from dmsim.discovery import autohunt as A
    f = tmp_path / "d.yaml"
    f.write_text("cards:\n  a: 4\n  b: 36\n", encoding="utf-8")
    d = A.load_deck(str(f))
    assert len(d) == 40 and d.count("a") == 4
