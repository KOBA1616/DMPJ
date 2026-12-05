"""大局観(plan.blend)あり/なしの物差し: 同じシード・同じ相手で公平探索を回し、勝率・勝ちターン・3〜4T勝ち率を出す。
  python tools/eval_blend.py --deck saga --games 12 [--out logs/macro_eval/saga.json]
登録済み(経路あり)/未登録のデッキを同じ手順で測る。相手は --opps（既定 knight_dmc, drill_lock）、先手は自分。"""
import argparse, json, sys, time
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dmsim import load_rules, play_api as PA  # noqa: E402
from dmsim.engine.core import Engine  # noqa: E402


def deck(n):
    return yaml.safe_load((ROOT / "data/decks" / f"{n}.yaml").read_text(encoding="utf-8"))["deck"]


def run(rules, d, o, seed, macro, budget, n_det, max_turn, order=False):
    eng = Engine.new_game(rules, [deck(d), deck(o)], seed, 0)
    vf = PA.macro_value_fn(deck(d)) if macro else None
    if macro == "learned":   # 大局観 + 学習した汎用 V（順位づけの加点）
        from dmsim.autofix import generic_value as L
        m = L.load()
        vf = L.with_model(vf, m, 1.0, vf.routes) if m else vf
    from dmsim.search.api import turn as T
    from dmsim.search.api import route_goal as RG
    from dmsim.plan import blend
    routes = vf.routes if vf is not None else blend.usable_routes(__import__("dmsim.plan.portfolio", fromlist=["x"]).RoutePortfolio.from_registry(), deck(d))
    T.ROUTE_WANT = blend.route_want(routes) if order and routes else None
    best = [0]
    def on_turn(e, ot, n):
        for r_ in routes:
            best[0] = max(best[0], RG.reached(e, r_.stages, 0))
        return False
    pc = PA.PlayConfig(seed=seed, max_turn=max_turn, budget=budget, n_det=n_det, value_fn=vf)
    try:
        r = PA.play_turns(eng, pc, PA.InfoLevel.FAIR, on_turn=on_turn).s.result or {}
    finally:
        T.ROUTE_WANT = None
    won = r.get("winner") == 0
    return {"seed": seed, "opp": o, "won": won, "turn": (r["turn"] + 1) // 2 if won else None, "reason": r.get("reason"), "stage": best[0]}


def summarize(rows):
    w = [x for x in rows if x["won"]]
    n = max(1, len(rows))
    return {"n": len(rows), "win": len(w) / n, "mean_turn": sum(x["turn"] for x in w) / len(w) if w else None,
            "kill_le4": sum(1 for x in w if x["turn"] <= 4) / n, "kill_le5": sum(1 for x in w if x["turn"] <= 5) / n,
            "mean_stage": sum(x.get("stage", 0) for x in rows) / n}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--opps", default="knight_dmc,drill_lock")
    ap.add_argument("--games", type=int, default=12, help="相手1デッキあたりの局数")
    ap.add_argument("--budget", type=int, default=100)
    ap.add_argument("--n-det", type=int, default=2)
    ap.add_argument("--max-turn", type=int, default=8)
    ap.add_argument("--learned", action="store_true", help="学習した汎用 V の腕も測る（data/autofix/value_models/_generic.json）")
    ap.add_argument("--order", action="store_true", help="手の優先順位に経路の段を効かせる腕も測る")
    ap.add_argument("--skip-base", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    rules = load_rules()
    res = {"deck": a.deck, "budget": a.budget, "n_det": a.n_det, "max_turn": a.max_turn}
    t0 = time.time()
    arms = ([] if a.skip_base else [("base", False)]) + [("macro", True)] + ([("order", "order")] if a.order else []) + ([("learned", "learned")] if a.learned else [])
    for name, macro in arms:
        rows = [run(rules, a.deck, o, s, bool(macro), a.budget, a.n_det, a.max_turn, order=(macro == "order")) for o in a.opps.split(",") for s in range(a.games)]
        res[name] = {"summary": summarize(rows), "rows": rows}
    res["seconds"] = round(time.time() - t0)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"deck": a.deck, "base": res.get("base", {}).get("summary"), "macro": res["macro"]["summary"], **({"learned": res["learned"]["summary"]} if "learned" in res else {}), "sec": res["seconds"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
