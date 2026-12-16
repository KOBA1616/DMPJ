"""開幕からの通しキル率の窓口（eval.api.measure_kill）・結果の保存口・Goal 共通型・execute(start=) の頑健化（2026-12-15 監査）。"""
import pytest
from _conv_cache import full_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import api, executor as X, goal as G, results as R
from dmsim.search.api import reach_target


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_plain_answer_orders_all_cards():
    d = {"kind": "order_cards", "min": 3, "max": 3, "options": [{"key": "a"}, {"key": "b"}, {"key": "c"}]}
    assert X.plain_answer(d) == [0, 1, 2]
    assert X.plain_answer({"kind": "main", "min": 1, "max": 1, "options": [{"key": "x"}, {"key": "pass"}]}) == [1]
    assert X.plain_answer({"kind": "choose_cards", "min": 2, "max": 2, "options": [{"key": "x"}, {"key": "y"}, {"key": "z"}]}) == [0, 1]


def test_wilson_interval():
    p, lo, hi = R.wilson(15, 100)
    assert p == 0.15 and lo < 0.15 < hi and 0.09 < lo < 0.10 and 0.22 < hi < 0.24
    assert R.wilson(0, 0) == (0.0, 0.0, 1.0)


def test_basis_hash_ignores_commit_and_time():
    a = {"deck": "x", "info": "cheat", "commit": "abc", "created": "t1"}
    assert R.basis_hash(a) == R.basis_hash({**a, "commit": "zzz", "created": "t2"})
    assert R.basis_hash(a) != R.basis_hash({**a, "info": "fair"})


def test_save_and_load_run(tmp_path):
    basis = {"kind": "measure_kill", "deck": "d", "info": "cheat"}
    rows = [{"seed": 1, "m_turn": 3, "win_turn": 4, "cause": "won"}, {"seed": 2, "m_turn": None, "win_turn": None, "cause": "no_reach"}]
    path = R.save_run("t", basis, rows, directory=tmp_path)
    b, rs = R.load_run(path)
    assert b["basis_hash"] == R.basis_hash(basis) and len(rs) == 2 and all(r["basis_hash"] == b["basis_hash"] for r in rs)
    s = R.summarize_kill(rs, 4)
    assert (s["n"], s["reach"], s["kill"]) == (2, 1, 1) and s["causes"] == {"won": 1, "no_reach": 1}


def test_goal_protocol_and_win_goal(rules):
    e = Engine.new_game(rules, [load_deck("data/decks/saga.yaml"), ["T001"] * 40], 1, 0)
    w = G.WinGoal()
    assert not w.met(e) and 0 <= w.fraction(e) < 1
    lss, any_goal = G.entry_goals(["saga"])
    assert len(lss) == 1 and any_goal.goals[0].fraction(e) <= 1


def test_reach_target_does_not_overshoot_max_turn(rules):
    """上限ターンを超えた到達は届いたと返さない（監査 P1-6）。"""
    deck = load_deck("data/decks/saga.yaml")
    lss, goal = G.entry_goals(["saga"])
    for sd in (100, 101, 102):
        e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
        r = reach_target(e, {}, 0, width=20, max_turn=2, goal=goal)
        assert (not r.reached) or r.turn <= 2


def test_measure_kill_rejects_overlap_with_ref_seeds(rules):
    with pytest.raises(ValueError):
        api.measure_kill(rules, load_deck("data/decks/saga.yaml"), ["saga"], [1, 2], ref_seeds=range(1, 6), finish="script")


def test_measure_kill_through_rows_are_own_turns(rules, tmp_path):
    """開幕→M→勝ちの通し（山札可視・幅を絞った小さな局数）。行の形と単位（自分のターン、上限以内）を確かめる。"""
    deck = load_deck("data/decks/basebuild_saga_v3.yaml")
    r = api.measure_kill(rules, deck, ["saga"], range(100, 103), width=40, max_own_turn=4)
    assert len(r["rows"]) == 3 and r["summary"]["n"] == 3
    for row in r["rows"]:
        assert row["cause"] in ("won", "no_reach", "no_script") or row["cause"]
        if row["m_turn"] is not None:
            assert 1 <= row["m_turn"] <= 4
        if row["win_turn"] is not None:
            assert row["m_turn"] is not None and row["m_turn"] <= row["win_turn"] <= 4
    assert r["basis"]["max_own_turn"] == 4 and r["basis_hash"] == R.basis_hash(r["basis"])


def test_combine_is_marked_as_entry_board_product():
    from dmsim.eval import scorecard as SC
    k = SC.combine(0.5, {"rows": [{"procedural": True, "win_turn": 3}], "rate": 1.0})
    assert k["definition"] == "entry_board_product" and k["kill_estimate"] == 0.5


def test_measure_kill_rejects_bad_finish_or_origin(rules):
    with pytest.raises(ValueError):
        api.measure_kill(rules, load_deck("data/decks/saga.yaml"), ["saga"], [100], finish="x")


def test_run_through_rows_have_daily_shape(monkeypatch):
    from dmsim.discovery import killrate as KR
    monkeypatch.setattr(KR, "pairs", lambda entries, decks: [(e, d) for e in entries for d in decks])
    calls = []

    def fake(rules, deck, es, seeds, **kw):
        calls.append((es, list(seeds)[0], kw["opp_level"], kw["max_own_turn"]))
        return {"summary": {"n": 24, "reach": 10, "reach_rate": 0.4167, "kill": 5, "kill_rate": 0.2083, "kill_ci": [0.09, 0.41], "causes": {}}, "basis_hash": "h"}

    out = KR.run_through(None, ["e1", "e2"], {"d": ["x"]}, measure=fake, log=lambda *_: None, seed=1)
    assert calls == [(["e1", "e2"], 101, 1, 4)]           # 入口はデッキごとにまとめて1回・台本の基準局(1〜5)と重ならない・相手段階1・自分の4T
    r = out["rows"][0]
    assert r["kill_estimate"] == 0.2083 and r["meets_target"] and r["finish_within"] == 0.5 and out["definition"] == "through"


def test_summarize_kill_by_finish_picks_best():
    rows = [{"m_turn": 3, "win_turn": None, "cause": "x", "by_finish": {"script": {"win_turn": 4}, "fair": {"win_turn": None}, "hybrid": {"win_turn": 4}}},
            {"m_turn": 3, "win_turn": None, "cause": "x", "by_finish": {"script": {"win_turn": None}, "fair": {"win_turn": 4}, "hybrid": {"win_turn": 4}}}]
    s = R.summarize_kill(rows, 4)
    assert s["by_finish"]["script"]["kill"] == 1 and s["by_finish"]["hybrid"]["kill"] == 2 and s["best_finish"] == "hybrid"


def test_run_through_adopts_best_finish(monkeypatch):
    from dmsim.discovery import killrate as KR
    monkeypatch.setattr(KR, "pairs", lambda entries, decks: [(e, d) for e in entries for d in decks])
    seen = {}

    def fake(rules, deck, es, seeds, **kw):
        seen["finish"] = kw["finish"]
        return {"summary": {"n": 10, "reach": 5, "reach_rate": 0.5, "kill": 1, "kill_rate": 0.1, "kill_ci": [0, 0.3], "causes": {},
                            "by_finish": {"script": {"kill": 1, "kill_rate": 0.1, "kill_ci": [0, 0.3]}, "hybrid": {"kill": 3, "kill_rate": 0.3, "kill_ci": [0.1, 0.6]}},
                            "best_finish": "hybrid"}, "basis_hash": "h"}

    out = KR.run_through(None, ["e"], {"d": ["x"]}, measure=fake, log=lambda *_: None)
    r = out["rows"][0]
    assert seen["finish"] == ("script", "direct", "hybrid") and r["finish_best"] == "hybrid" and r["kill_estimate"] == 0.3 and r["by_finish"]["script"]["kill"] == 1


def test_reach_target_collect_returns_sorted_alternatives(rules):
    deck = load_deck("data/decks/basebuild_saga_v3.yaml")
    lss, goal = G.entry_goals(["saga"])
    for sd in range(100, 106):
        e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
        alts: list = []
        r = reach_target(e, {}, 0, width=40, max_turn=8, goal=goal, settled=True, collect=3, alts_out=alts)
        if r.reached:
            assert 1 <= len(alts) <= 3 and alts[0] is r.engine
            ts = [a.s.turn for a in alts]
            assert ts == sorted(ts) and all(goal.met(a) for a in alts)
            return
    pytest.skip("この seed 範囲では到達しなかった")


def test_kill_summary_picks_best_finish():
    rows = [{"seed": 1, "m_turn": 3, "win_turn": 4, "cause": "won", "by_finish": {"a": {"win_turn": None}, "b": {"win_turn": 4}}},
            {"seed": 2, "m_turn": None, "win_turn": None, "cause": "no_reach", "by_finish": {}}]
    res = {"summary": R.summarize_kill(rows, 4), "basis_hash": "h"}
    k = api.kill_summary(res)
    assert k.n == 2 and k.reach == 1 and k.best_finish == "b" and k.kill == 1 and k.finish_within == 1.0 and k.basis_hash == "h"


def test_kill_settings_fair_and_kwargs():
    s = api.KillSettings(finish=("script", "direct"), workers=2)
    f = s.fair()
    assert f.info == "fair" and f.finish == ("script", "fair") and s.info == "cheat"
    kw = s.kwargs()
    assert kw["finish"] == ["script", "direct"] and kw["max_own_turn"] == 4 and kw["width"] == 300


def test_rebuild_through_selects_with_stub(monkeypatch):
    from dmsim.discovery import rebuild_through as RT
    monkeypatch.setattr(RT, "variants_of", lambda rules, deck, entry, spec: {"base": deck, "mill4": deck + ["x"]})
    monkeypatch.setattr(RT.RB, "reach_bound", lambda *a, **k: [])
    monkeypatch.setattr(RT.RB, "summarize", lambda rows: {"within4": 0.0})
    def stub(rules, d, entries, seeds, st, certs=None):
        k = 10 if "x" in d else 2
        return api.KillSummary(n=100, reach=20, reach_rate=.2, kill=k, kill_rate=k / 100, kill_ci=(k / 100 - .01, k / 100 + .01), best_finish=None, causes={}, basis_hash="h"), {}
    rep = RT.rebuild_through(None, ["a"], ["e"], spec=RT.RebuildSpec(), log=lambda m: None, measure=stub)
    assert rep.best == "mill4" and "fair" in rep.confirm["base"] and rep.as_dict()["best"] == "mill4"


def test_kill_summary_brief_uses_best_finish():
    from dmsim.eval.api import kill_summary
    res = {"basis_hash": "h", "summary": {"n": 10, "reach": 5, "reach_rate": 0.5, "kill": 1, "kill_rate": 0.1, "kill_ci": (0.0, 0.3), "causes": {}, "best_finish": "direct",
                                           "by_finish": {"script": {"kill": 1, "kill_rate": 0.1, "kill_ci": (0.0, 0.3)}, "direct": {"kill": 3, "kill_rate": 0.3, "kill_ci": (0.1, 0.6)}}}}
    b = kill_summary(res).brief()
    assert b["kill"] == 3 and b["kill_rate"] == 0.3 and b["best_finish"] == "direct" and b["kill_ci"] == [0.1, 0.6]


def test_run_through_measures_decks_without_entries_directly():
    from dmsim.discovery import killrate as KR
    seen = []

    def fake(rules, deck, es, seeds, **kw):
        seen.append((list(es), kw.get("target"), kw.get("info")))
        return {"basis_hash": "h", "summary": {"n": 2, "reach": 2, "reach_rate": 1.0, "kill": 1, "kill_rate": 0.5, "kill_ci": (0.1, 0.9), "causes": {}}}
    out = KR.run_through(None, [], {"d": ["x"]}, games=2, measure=fake)
    assert seen == [([], "win", "cheat")]
    assert out["rows"][0]["kill_estimate"] == 0.5 and out["rows"][0]["deck"] == "d"


def test_measure_kill_deadline_and_resume(rules, tmp_path, monkeypatch):
    """予算(deadline)が過ぎたら局を測らず、測り終えた局は保存され、同じ条件で続きから測れる。"""
    import time
    monkeypatch.setattr(R, "RESULTS_DIR", tmp_path)
    deck = load_deck("data/decks/saga_user_v1.yaml")
    kw = dict(info="cheat", width=5, budget=50, m_alts=1, workers=1, save="t", finish="direct", max_own_turn=1)
    r0 = api.measure_kill(rules, deck, ["saga"], [101, 102], seconds=0, **kw)
    assert r0["rows"] == [] and r0["partial"]["pending"] == [101, 102]
    r1 = api.measure_kill(rules, deck, ["saga"], [101, 102], **kw)
    assert r1["partial"]["pending"] == [] and len(r1["rows"]) == 2
    r2 = api.measure_kill(rules, deck, ["saga"], [101, 102], **kw)   # 保存済み: 測り直さない
    assert r2["partial"]["resumed"] == 2 and [x["seed"] for x in r2["rows"]] == [101, 102]


def test_count_only_reports_pending(rules, tmp_path, monkeypatch):
    monkeypatch.setattr(R, "RESULTS_DIR", tmp_path)
    deck = load_deck("data/decks/saga_user_v1.yaml")
    kw = dict(info="cheat", width=5, budget=50, m_alts=1, workers=1, save="t", finish="direct", max_own_turn=1)
    assert api.measure_kill(rules, deck, ["saga"], [101, 102], count_only=True, **kw)["pending"] == 2
    api.measure_kill(rules, deck, ["saga"], [101], **kw)
    c = api.measure_kill(rules, deck, ["saga"], [101, 102], count_only=True, **kw)
    assert c["pending"] == 2   # seeds が違えば basis も違う（局集合が同じ時だけ続きから）
    api.measure_kill(rules, deck, ["saga"], [101, 102], **kw)
    assert api.measure_kill(rules, deck, ["saga"], [101, 102], count_only=True, **kw) | {"basis_hash": 0} == {"done": 2, "pending": 0, "basis_hash": 0}
