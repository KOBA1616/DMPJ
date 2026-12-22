"""勝ち切りの公平探索の比較: 多数決（vote）対 分布方式（dist）。入口 M の盤面（シードで配り直し、相手段階1）から、自分の --turns ターン以内に勝つか。
  python tools/run_quiet.py -- python tools/fair_finish_bench.py --entries saga,akashic,drill_lock --modes vote,dist3,dist3c --seeds 24
1局1行で logs/budget/fairfinish.jsonl に追記し、済んだ局は飛ばす。1手の予算はどの方式も budget×n_det の同じ総量（vote は途中で確定すれば打ち切る）。"""
import argparse, json, re, signal, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.eval import executor as X, loop_entry as L
from dmsim.search.api import FairTurnSearch, own_turn, run_turns

OUT = Path("logs/budget/fairfinish.jsonl")
_R = {}
LIMIT = 150      # 1局の実時間の上限（秒）。超えたら勝ちなし・誤りとして記録する


def one(a):
    entry, mode, sd, turns, budget, n_det = a
    if "r" not in _R:
        _R["r"] = load_rules()
    rules = _R["r"]
    row = {"entry": entry, "mode": mode, "seed": sd, "turns": turns, "budget": budget, "n_det": n_det, "win": False, "turn": None}
    m = re.fullmatch(r"dist(\d+)(c?)", mode)
    kw = {"mode": "dist", "branches": int(m[1]), "commit": bool(m[2])} if m else {"mode": "vote"}
    t = time.process_time()

    def late(*_):
        raise TimeoutError(f"{LIMIT} 秒")
    signal.signal(signal.SIGALRM, late)
    signal.alarm(LIMIT)
    try:
        eng, _deck, opp = X.build_start(rules, L.load(entry), sd, 1)
        t0, cur, st = own_turn(eng, 0), [eng], {"nodes": 0}

        def take(e, ot):
            fs = FairTurnSearch(0, budget, n_det, sd * 7919 + ot, opp_policy=opp.policy, **kw)
            e = fs.run(e)
            st["nodes"] += fs.nodes
            return e, False
        run_turns(cur, 0, t0 + turns - 1, opp.policy, take)
        r = cur[0].s.result or {}
        row.update(win=r.get("winner") == 0, turn=own_turn(cur[0], 0, r["turn"]) - t0 + 1 if r.get("winner") == 0 else None, nodes=st["nodes"],
                   opp_deck=len(cur[0].zlist("deck", 1)), opp_shields=len(cur[0].zlist("shield", 1)))
    except Exception as ex:
        row["error"] = f"{type(ex).__name__}: {ex}"
    signal.alarm(0)
    row["cpu"] = round(time.process_time() - t, 2)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entries", required=True); ap.add_argument("--modes", default="vote,dist3")
    ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--first-seed", type=int, default=300)
    ap.add_argument("--turns", type=int, default=2); ap.add_argument("--budget", type=int, default=150); ap.add_argument("--n-det", type=int, default=8)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--table", action="store_true", help="測らずに表だけ出す")
    a = ap.parse_args()
    ents, modes, seeds = a.entries.split(","), a.modes.split(","), range(a.first_seed, a.first_seed + a.seeds)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(x) for x in OUT.read_text().splitlines()] if OUT.exists() else []
    k = lambda r: (r["entry"], r["mode"], r["seed"], r["turns"], r["budget"], r["n_det"])
    done = {k(r) for r in rows}
    todo = [t for s in seeds for e in ents for m in modes if (t := (e, m, s, a.turns, a.budget, a.n_det)) not in done]
    if todo and not a.table:
        _R["r"] = load_rules()
        with Pool(a.workers) as p, OUT.open("a") as f:
            for r in p.imap_unordered(one, todo, chunksize=1):
                rows.append(r); f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
    by = {k(r): r for r in rows}
    for e in ents:
        for m in modes:
            rs = [by[q] for s in seeds if (q := (e, m, s, a.turns, a.budget, a.n_det)) in by]
            if rs:
                ref = [(by[q]["win"], r["win"]) for r in rs if (q := (e, modes[0], r["seed"], a.turns, a.budget, a.n_det)) in by]
                print(f"{e} {m}: 勝ち {sum(r['win'] for r in rs)}/{len(rs)} CPU秒/局 {sum(r['cpu'] for r in rs)/len(rs):.1f} "
                      f"対{modes[0]} +{sum(y and not x for x, y in ref)}/-{sum(x and not y for x, y in ref)} 誤り {sum('error' in r for r in rs)}")


if __name__ == "__main__":
    main()
