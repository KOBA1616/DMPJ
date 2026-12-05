"""届かない組の判定と組み直し（dmsim.discovery.rebuild）。計画は偽物で差し替え、解析だけ確かめる。"""
from types import SimpleNamespace

from dmsim.discovery import backplan as B
from dmsim.discovery import rebuild as R


def fake_plan_factory(good: set):
    def plan(rules, goal, pool, by_turn=None):
        n = sum(1 for c in pool if c in good)
        turn = 4 if n >= 4 else 6
        return SimpleNamespace(turn=turn, reach_prob=min(0.05 * n, 1.0), need_in_hand=["core"], steps=[{"cast": ["core:1"]}], unresolved=[])
    return plan


GOAL = B.Goal([B.Part("core", "bz", 1)])
DECK = ["core"] * 4 + ["x"] * 4 + ["y"] * 4 + ["z"] * 28


def test_needs_rebuild_by_ceiling():
    pf = fake_plan_factory({"g"})
    c = R.ceiling(None, GOAL, DECK, plan_fn=pf)
    assert c["reach_prob"] == 0.0 and c["plan_turn"] == 6 and R.needs_rebuild(c)
    assert "core" in c["keep"]


def test_rebuild_swaps_noncore_and_keeps_core():
    pf = fake_plan_factory({"g1", "g2", "g3"})
    r = R.rebuild(None, GOAL, DECK, plan_fn=pf, cands={"prep": ["g1", "g2", "g3"]}, max_steps=3)
    assert r["deck"].count("core") == 4 and len(r["deck"]) == 40
    assert r["after"]["reach_prob"] > r["before"]["reach_prob"] and r["swaps"]


def test_run_rebuild_skips_and_saves(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "_goal", lambda e: GOAL)
    pf = fake_plan_factory({"g1", "g2", "g3", "g4"})
    out = R.run_rebuild(None, ["e"], {"d": DECK, "d_fill_a": DECK, "other": ["q"] * 40}, plan_fn=pf, cands={"prep": ["g1", "g2", "g3", "g4"]}, out_dir=tmp_path, log=lambda *_: None)
    assert out["judged"] == 1 and out["need_rebuild"] == 1
    assert (tmp_path / "rebuilt_e_d.yaml").exists()


def test_run_rebuild_measures_before_after(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "_goal", lambda e: GOAL)
    pf = fake_plan_factory({"g1", "g2", "g3", "g4"})
    calls = []

    def m(rules, e, dk, seeds, max_turn=4, **kw):
        calls.append(len(list(seeds)))
        return {"kill_estimate": 0.1 * len(calls)}, None
    out = R.run_rebuild(None, ["e"], {"d": DECK}, plan_fn=pf, cands={"prep": ["g1", "g2", "g3", "g4"]}, out_dir=tmp_path, log=lambda *_: None, measure_games=8, measure=m)
    row = out["rows"][0]
    assert calls == [8, 8] and row["kill_before"] == 0.1 and row["kill_after"] == 0.2


def test_hand_only_entry_is_judged(monkeypatch):
    monkeypatch.setattr(R, "_goal", lambda e: B.Goal([]))
    monkeypatch.setattr(R.KR, "parts_of", lambda e: {"core": 1})
    monkeypatch.setattr(R, "hand_sim_ceiling", lambda rules, e, d, by_turn=4, **kw: {"plan_turn": None, "reach_prob": 0.4, "keep": ["core"]})
    out = R.run_rebuild(None, ["e"], {"d": DECK}, save=False, log=lambda *_: None)
    row = out["rows"][0]
    assert out["judged"] == 1 and row["reach_ceiling"] == 0.4 and row["needs_rebuild"] is False


def test_stop_condition_uses_finish_rate(monkeypatch):
    monkeypatch.setattr(R, "_goal", lambda e: GOAL)
    pf = fake_plan_factory({"g1", "g2", "g3", "g4"})   # 上限は 0.05 刻み
    out = R.run_rebuild(None, ["e"], {"d": DECK}, plan_fn=pf, cands={"prep": ["g1", "g2", "g3", "g4"]}, save=False, log=lambda *_: None, finish={"e": 0.5})
    row = out["rows"][0]
    assert row["reach_needed"] == 0.3 and row["needs_rebuild"]


def test_finish_rates_from_killrate():
    from dmsim.discovery import autohunt as AH
    kr = {"rows": [{"entry": "a", "finish_within": 0.25}, {"entry": "a", "finish_within": 0.5}, {"entry": "b", "skipped": "budget"}]}
    assert AH.finish_rates(kr) == {"a": 0.5} and AH.finish_rates(None) == {}


def test_ensure_route_makes_missing_route_and_measure_deck_uses_it(tmp_path, monkeypatch):
    """経路が無い入口×デッキでも、測る前に自動経路を作る（ルートは常にある）。"""
    from dmsim.discovery import killrate as KR
    from dmsim.eval import scorecard as SC
    from dmsim.search.api import route_goal as RG
    monkeypatch.setattr(RG, "ROUTE_DIR", tmp_path)
    from _conv_cache import full_rules
    rules = full_rules()
    deck = ["dm22ex2-021"] * 4 + ["dmrp03-036"] * 4 + ["dm22ex1-007"] * 4
    assert SC.auto_route_for("saga", deck) is None
    name = KR.ensure_route(rules, "saga", deck)
    assert (tmp_path / f"{name}.yaml").exists() and SC.auto_route_for("saga", deck) == name
    assert KR.ensure_route(rules, "saga", deck) == name   # 2回目は作り直さない


def test_default_route_uses_injected_factory(tmp_path, monkeypatch):
    """S4 の default_route は注入された工場でだけ経路を作る（グローバル登録も動的 import も無い）。"""
    from dmsim.eval import scorecard as SC
    assert not hasattr(SC, "ROUTE_FACTORY")
    monkeypatch.setattr(SC, "auto_route_for", lambda e, d: None)
    assert SC.default_route(None, "x", ["a"]) is None
    assert SC.default_route(None, "x", ["a"], lambda r, e, d: "made") == "made"


def test_registry_cert_row_resolves_cert_rows():
    from dmsim.base import registry as R
    reg = {"entries": [{"id": "a", "certificate": {}}], "rejected": [{"id": "a_cert", "certificate": {"moves": [1]}}, {"id": "b", "certificate": {"moves": [2]}}]}
    assert R.cert_id("a") == "a_cert" and R.base_id("a_cert") == "a" and R.base_id("a") == "a"
    assert R.cert_row("a", reg)["id"] == "a_cert" and R.cert_row("b", reg)["id"] == "b" and R.cert_row("zz", reg) is None
    reg["rejected"].append({"id": "q", "cert_of": "c", "certificate": {"moves": [3]}})
    assert R.cert_of(reg["rejected"][-1]) == "c" and R.cert_row("c", reg)["id"] == "q" and R.cert_of({"id": "a"}) is None


def test_run_eval_connects_route_to_value_fn(monkeypatch):
    """EvalSettings.route / route_entry が harness の value_fn になる（デッキ全体評価にも経路がつながる）。"""
    from dmsim.eval import api as A
    from dmsim.eval import harness as H
    from dmsim.search.api import route_goal as RG
    seen = {}
    monkeypatch.setattr(H, "run_eval", lambda rules, cfg: seen.setdefault("cfg", cfg) and {"cells": {}})
    monkeypatch.setattr(RG, "load", lambda n: [n])
    monkeypatch.setattr(RG, "make_value_fn", lambda stages, **kw: ("vf", tuple(stages), kw["mult"]))
    cand = A.Candidate(name="d", deck=["a"] * 40)
    A.run_eval(None, cand, A.EvalSettings(opp_deck=("b",) * 40, route_entry="saga", route_factory=lambda r, e, d: "made"), 1)
    assert seen["cfg"].value_fn == ("vf", ("made",), 5.0)


def test_play_api_route_value_fn_and_shared_defaults(monkeypatch):
    from dmsim import play_api as PA
    from dmsim.search.api import route_goal as RG
    monkeypatch.setattr(RG, "load", lambda n: [n])
    monkeypatch.setattr(RG, "make_value_fn", lambda st, **kw: (tuple(st), kw))
    assert PA.route_value_fn("r") == (("r",), {"mult": 5.0, "partial": True})   # 既定は RG.DEFAULT_OPTS が正本
    assert PA.route_value_fn("r", mult=2.0, route_want=False)[1]["mult"] == 2.0
    assert PA.PlayConfig(route="r").route == "r"


def test_cert_of_is_optional_and_kept_out_of_fingerprint():
    from dmsim.base import registry as R
    base = dict(id="x", name="n", split="discovered", types=["loop"], core=[{"id": "a", "name": "A", "role": "r", "part": "loop"}], win="effect")
    a, b = R.Candidate(**base), R.Candidate(**base, cert_of="y")
    assert "cert_of" not in a.to_dict() and a.digest() != b.digest() and b.to_dict()["cert_of"] == "y"


def test_measure_settings_overrides_and_is_recorded(monkeypatch):
    from dmsim.eval import api as A
    from dmsim.eval import scorecard as SC
    seen = {}
    monkeypatch.setattr(A, "measure_assembly", lambda rules, entry, deck, seeds, **kw: seen.update(kw) or [])
    st = A.MeasureSettings(max_turn=3, budget=50, opp_level=0, route_opts={"mult": 2.0})
    out = SC.measure_deck(None, "saga", ["a"], range(1, 25), route="r", settings=st)
    assert seen["max_turn"] == 3 and seen["budget"] == 50 and seen["opp_level"] == 0 and seen["route_opts"] == {"mult": 2.0}
    assert out["settings"] == {"max_turn": 3, "budget": 50, "opp_level": 0, "route_opts": {"mult": 2.0}}
