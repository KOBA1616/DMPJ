from dmsim import deckplan as D
from dmsim.deckplan import change as C
from dmsim.eval.deckeval import AcceptRule, decide
from dmsim.deckplan.spec import from_dict
import random


def test_record_and_check():
    p = D.load("data/deckplans/mono_red_beatdown_v0.yaml")
    r = D.check(p)
    assert r["issues"] == [] and r["unverified"] and p.size() == 40
    d = p.to_dict(); d["future_field"] = 1
    assert from_dict(d).to_dict()["future_field"] == 1   # 未知項目は保持
    d["schema_version"] = 99
    try:
        from_dict(d); assert False
    except ValueError:
        pass


def test_limit_and_swap():
    p = D.load("data/deckplans/mono_red_beatdown_v0.yaml")
    ch = C.Change("swap", [("こたつむり", -1), ("X", 1)])
    q = C.apply(p, ch)
    assert q.size() == 40 and q.plan_id() != p.plan_id()
    try:
        C.apply(p, C.Change("swap", [("こたつむり", -1), ("カンゴク入道", 1)])); assert False
    except ValueError:
        pass
    assert C.PROPOSERS["swap"](p, random.Random(0), ["X", "Y"], n=3)


def test_decide_rules():
    rule = AcceptRule(turn=3)
    base = {(s, 0): None for s in range(40)}
    cand = {(s, 0): 3 for s in range(40)}
    assert decide(base, cand, rule, False)["verdict"] == "accept"
    assert decide(base, cand, rule, True)["verdict"] == "hold_unverified"
    assert decide(cand, base, rule, False)["verdict"] == "reject"
    assert decide(base, base, rule, False)["verdict"] == "inconclusive"
    assert decide(base, {(0, 0): 1}, rule, False)["verdict"] == "invalid"


def test_improve_loop_with_fake_scorer(tmp_path):
    p = D.load("data/deckplans/mono_red_beatdown_v0.yaml")
    res = lambda e: ("id_" + e.name, D.CONFIRMED)
    def scorer(ids):                       # こたつむりを減らすほど強い、という偽の評価
        n = ids.count("id_こたつむり")
        return {(s, 0): (3 if s % 4 >= n else None) for s in range(40)}
    out = D.improve(p, scorer, res, ["Y"], tmp_path / "l.jsonl", rounds=2, seed=1, n=20, rule=AcceptRule(turn=3))
    assert (tmp_path / "l.jsonl").read_text().count("\n") > 0
    assert out.size() == 40


def test_auto_improve_adopts_and_protects(tmp_path, monkeypatch):
    from dmsim.deckplan import auto as A
    from dmsim.base.workspace import load_rules
    rules = load_rules()
    ids = list(rules.cards)[:10]
    deck = [i for i in ids[1:] for _ in range(4)] + [ids[0]] + [ids[1]] * 0 + [ids[2]] * 0 + [ids[3]] * 0
    deck += [list(rules.cards)[10]] * 3
    combo = {"id": "t", "parts": [{"name": rules.cards[ids[0]].name, "role": "core"}]}
    # 候補に「部品を増やすほど強い」偽の評価を差す
    core = ids[0]
    monkeypatch.setattr(A, "harness_scorer", lambda *a, **k: (lambda d: {(s, 0): (3 if s % 5 >= 4 - d.count(core) else None) for s in range(60)}))
    out = A.auto_improve(rules, deck, [], combo, [], tmp_path / "l.jsonl", rounds=1, kinds=("add_parts",), n=20, out_dir=tmp_path)
    assert out["adopted"] and out["final"] != out["base"]
    import yaml
    saved = yaml.safe_load(open(out["path"], encoding="utf-8"))
    assert sum(e["count"] for e in saved["entries"]) == 40
    base = A.proposal_from_ids(rules, deck)
    assert A.make_resolver(rules)(base.entries[0])[1] == D.CONFIRMED
    assert A.make_resolver(rules)(D.Entry("存在しない札", 1))[1] == D.UNCONVERTED


def test_spec_with_deck_replaces_deck_only():
    from dmsim.eval.deckeval import spec_with_deck
    setup = {"p0": {"hand": ["a", "T"], "mana": ["m"], "graveyard": ["g"], "deck": ["x"]}, "p1": {}, "deck_size": 1}
    s = spec_with_deck(setup, ["a", "a", "m", "z", "z"])
    assert s["p0"]["hand"] == ["a", "T"] and s["p0"]["deck"] == ["a", "z", "z"] and s["deck_size"] == 3
    assert setup["p0"]["deck"] == ["x"]       # 元は変えない


def test_scorer_workers_merge(monkeypatch):
    import dmsim.eval.harness as H
    from dmsim.eval.deckeval import harness_scorer
    monkeypatch.setattr(H, "run_eval", lambda rules, cfg: {"cells": {H.cell_key("d", "fair", 1.0): {"per_game": [(s, 0, 3) for s in cfg.seeds]}}})
    out = harness_scorer(None, [], list(range(10)), workers=3)(["x"])
    assert sorted(out) == [(s, 0) for s in range(10)]


def test_two_stage_screens_then_adopts(tmp_path, monkeypatch):
    from dmsim.deckplan import auto as A
    from dmsim.base.workspace import load_rules
    rules = load_rules()
    ids = list(rules.cards)
    core = ids[0]
    deck = [i for i in ids[1:10] for _ in range(4)] + [core]
    deck += [ids[10]] * 3
    combo = {"id": "t", "parts": [{"name": rules.cards[core].name, "role": "core"}]}
    calls = []

    def fake(rules_, opp, seeds, rule, setup=None, workers=1, base_budget=200, **kw):
        def sc(d):
            calls.append(base_budget)
            kt = {(s, 0): (3 if s % 5 >= 4 - d.count(core) else None) for s in range(60)}
            return {k: (v, 0.0 if v is None else 1.0) for k, v in kt.items()} if kw.get("stage_spec") is not None else kt   # 粗比較は (キルターン, 段階進捗)
        return sc
    monkeypatch.setattr(A, "harness_scorer", fake)
    out = A.two_stage(rules, deck, [], combo, [], tmp_path / "l.jsonl", kinds=("add_parts",), n=8, coarse_budget=10, top_k=2, out_dir=tmp_path)
    assert out["adopted"] and out["passed_coarse"] >= 1
    assert 10 in calls and 200 in calls and calls.count(200) <= 3     # 粗い測定が多数、通常予算は base＋上位のみ


def test_cut_unused_and_trim_parts():
    p = from_dict({"name": "d", "entries": [{"name": "A", "count": 3}, {"name": "B", "count": 2}, {"name": "C", "count": 3}, {"name": "D", "count": 4}]})
    rng = random.Random(0)
    cu = C.PROPOSERS["cut_unused"](p, rng, n=5, unused=["B", "A", "Z"], protect={"A"}, adds=["A", "X", "D"])
    assert cu and all(c.ops[0][0] == "B" and c.ops[1][0] in ("A", "X") for c in cu)     # 保護札は抜かない・4枚ある札は足さない
    tp = C.PROPOSERS["trim_parts"](p, rng, ["A", "B"], n=3)
    assert tp and all(c.ops == [("A", -1), ("C", 1)] for c in tp)


def test_two_stage_resumes_fine_from_pending(tmp_path, monkeypatch):
    from dmsim.deckplan import auto as A
    from dmsim.base.workspace import load_rules
    rules = load_rules()
    ids = list(rules.cards)
    core = ids[0]
    deck = [i for i in ids[1:10] for _ in range(4)] + [core] + [ids[10]] * 3
    combo = {"id": "t", "parts": [{"name": rules.cards[core].name, "role": "core"}]}
    calls = []

    def fake(rules_, opp, seeds, rule, setup=None, workers=1, base_budget=200, **kw):
        def sc(d):
            calls.append(base_budget)
            kt = {(s, 0): (3 if s % 5 >= 4 - d.count(core) else None) for s in range(60)}
            return {k: (v, 0.0 if v is None else 1.0) for k, v in kt.items()} if kw.get("stage_spec") is not None else kt
        return sc
    monkeypatch.setattr(A, "harness_scorer", fake)
    day1 = A.two_stage(rules, deck, [], combo, [], tmp_path / "l.jsonl", kinds=("add_parts",), n=8, coarse_budget=10, top_k=0, out_dir=tmp_path)
    assert not day1["adopted"] and day1["pending"] and 200 not in calls            # 再比較に進めず候補が残る
    calls.clear()
    day2 = A.two_stage(rules, deck, [], combo, [], tmp_path / "l.jsonl", kinds=("add_parts",), n=8, coarse_budget=10, top_k=2, out_dir=tmp_path,
                       resume={"base": day1["base"], "items": day1["pending"]})
    assert day2["adopted"] and 10 not in calls and 200 in calls                     # 粗比較をやり直さず再比較から


def test_budget_update_keeps_pending():
    from dmsim.deckplan import budget as B
    h = {}
    B.update(h, "x", {"sec": 10.0, "evaluated": 3, "complete": False, "base": "abc", "pending": [{"kind": "k"}]}, 3, 8, 1.0)
    assert h["x"]["pending_base"] == "abc" and h["x"]["pending"] == [{"kind": "k"}]
