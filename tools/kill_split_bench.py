"""通しキルを、到達と勝ち切りに分けて同じ局で比べる（公平）。見かけのループを目標に入れず、周を始められる M だけを本物の到達に数える。
  python tools/run_quiet.py -- python tools/kill_split_bench.py --pairs saga_user_v1:saga --arms k3w120h1,dist3c --finish vote,dist3c --seeds 48 --first-seed 500
1局ごとに、到達方式 arm で M まで進め、着いた局面から勝ち切り方式 finish をそれぞれ続ける（到達は1回だけ）。相手段階1、自分の4ターン目まで。
到達方式の書き方は tools/reach_arm_bench.py と同じ。結果は logs/budget/killsplit.jsonl に1局1行で追記し、済んだ局は飛ばす。"""
import argparse, json, re, signal, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import goal as G, loop_entry as L
from dmsim.eval.reach_bound import loop_ready
from dmsim.play_api import global_turns
from dmsim.search.api import FairTurnSearch, fair_reach, fair_reach_dist, own_turn, resistance, run_turns
from reach_arm_bench import arm_kw

OUT = Path("logs/budget/killsplit.jsonl")
_R = {}
LIMIT = 300      # 勝ち切り1回の実時間の上限（秒）


def finish(deck, eng, mode, sd, budget, n_det, opp, laps):
    m = re.fullmatch(r"dist(\d+)(c?)", mode)
    kw = {"mode": "dist", "branches": int(m[1]), "commit": bool(m[2])} if m else {"mode": "vote"}
    if laps is not None:
        kw["laps"] = laps
    cur = [eng.clone()]

    def late(*_):
        raise TimeoutError
    t = time.process_time()
    signal.signal(signal.SIGALRM, late)
    signal.alarm(LIMIT)
    out = {"win": False}
    try:
        def take(e, ot):
            return FairTurnSearch(0, budget, n_det, sd * 7919 + ot, opp_policy=opp.policy, **kw).run(e), False
        run_turns(cur, 0, 4, opp.policy, take)
        r = cur[0].s.result or {}
        if r.get("winner") == 0 and own_turn(cur[0], 0, r["turn"]) <= 4:
            out = {"win": True, "turn": own_turn(cur[0], 0, r["turn"])}
    except TimeoutError:
        out["error"] = "timeout"
    signal.alarm(0)
    out["cpu"] = round(time.process_time() - t, 2)
    return out


def one(a):
    deck, entries, arm, sd, modes, budget, n_det = a
    if "r" not in _R:
        _R["r"] = load_rules()
    rules, ents = _R["r"], entries.split("+")
    dk = load_deck(f"data/decks/{deck}.yaml")
    lss, goal = G.entry_goals(ents, certs={})
    certs = G.entry_certs(ents, {})
    opp, odeck = resistance(1)
    e = Engine.new_game(rules, [dk, list(odeck)], sd, sd % 2)
    opp.setup(e)
    kind, kw = arm_kw(arm)
    f = (lambda *x, **y: fair_reach(*x, "beam", mode="vote", **y)) if kind == "vote" else fair_reach_dist
    t = time.process_time()
    r = f(e, goal, max_turn=global_turns(4), seed=sd, opp_policy=opp.policy, **kw)
    row = {"deck": deck, "entry": entries, "arm": arm, "seed": sd, "budget": budget, "n_det": n_det, "board": r["reached"], "real": False, "reach_cpu": round(time.process_time() - t, 2), "fin": {}}
    if r["reached"]:
        eng = r["engine"]
        row["turn"] = own_turn(eng, 0)
        for g, ls, n in zip(goal.goals, lss, ents):
            if g.met(eng):
                rd = loop_ready(eng, certs.get(n), set(L.core_ids(ls)), deadline_turn=8 - (1 if sd % 2 == 0 else 0))
                row["why"] = rd["why"]
                if rd["turn"] is not None:
                    row["real"] = True
                    break
        from dmsim.eval import lapbook as LB
        met = next(n for g, n in zip(goal.goals, ents) if g.met(eng))
        laps = LB.resolve("auto", rules.cards, dk, {met: json.loads(L.load(met).to_json())}).get(met)
        row["laps"] = laps is not None
        for m in modes.split(","):
            row["fin"][m] = finish(deck, eng, m, sd, budget, n_det, opp, laps)
    return row


def table(rows, pairs, arms, modes, seeds, budget, n_det):
    by = {(r["deck"], r["entry"], r["arm"], r["seed"]): r for r in rows if r["budget"] == budget and r["n_det"] == n_det}
    for d, e in pairs:
        ss = [s for s in seeds if all((d, e, a, s) in by for a in arms)]      # どの方式も済んだ局だけで比べる
        for a in arms:
            rs = [by[(d, e, a, s)] for s in ss]
            if not rs:
                continue
            n = len(rs)
            ks = []
            for m in modes:
                w = [bool(r["fin"].get(m, {}).get("win")) for r in rs]
                ref = [bool(by[(d, e, arms[0], s)]["fin"].get(modes[0], {}).get("win")) for s in ss]
                ks.append(f"{m} キル{sum(w)}(+{sum(x and not y for x, y in zip(w, ref))}/-{sum(y and not x for x, y in zip(w, ref))}) "
                          f"CPU{sum(r['fin'].get(m, {}).get('cpu', 0) for r in rs)/n:.1f} 時間切れ{sum('error' in r['fin'].get(m, {}) for r in rs)}")
            print(f"{d} {a}: {n}局 盤面{sum(r['board'] for r in rs)} 本物{sum(r['real'] for r in rs)} 到達CPU{sum(r['reach_cpu'] for r in rs)/n:.1f} | " + " | ".join(ks))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True, help="デッキ:入口+入口 をカンマ区切り")
    ap.add_argument("--arms", required=True); ap.add_argument("--finish", default="vote,dist3c")
    ap.add_argument("--seeds", type=int, default=48); ap.add_argument("--first-seed", type=int, default=500)
    ap.add_argument("--budget", type=int, default=150); ap.add_argument("--n-det", type=int, default=8)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    pairs = [tuple(p.split(":")) for p in a.pairs.split(",")]
    arms, seeds = a.arms.split(","), range(a.first_seed, a.first_seed + a.seeds)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(x) for x in OUT.read_text().splitlines()] if OUT.exists() else []
    done = {(r["deck"], r["entry"], r["arm"], r["seed"], r["budget"], r["n_det"]) for r in rows}
    todo = [(d, e, arm, s, a.finish, a.budget, a.n_det) for s in seeds for d, e in pairs for arm in arms if (d, e, arm, s, a.budget, a.n_det) not in done]
    if todo and not a.table:
        with Pool(a.workers) as p, OUT.open("a") as f:
            for r in p.imap_unordered(one, todo, chunksize=1):
                rows.append(r); f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
    table(rows, pairs, arms, a.finish.split(","), seeds, a.budget, a.n_det)


if __name__ == "__main__":
    main()
