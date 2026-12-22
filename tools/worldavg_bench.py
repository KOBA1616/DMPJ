"""公平な M 到達の、根の手の比べ方の比較（fair_reach の票 対 worldavg の平均）。同じ局・同じ入口で、到達と CPU 秒を1局1行で追記する（済んだ局は飛ばす）。
  python tools/run_quiet.py -- python tools/worldavg_bench.py --pairs saga_user_v1:saga --arms base,avg2c --seeds 24 --first-seed 300
腕の書き方: base=票1×180（決定化）、voteN=票N×180、k3=PR #941 の既定、kKwWhH=次の1枚をK種・幅W・先読みH、distB[c][hH][wW][eP]=分布方式（B 本に分ける、P=締め切りのターンに着く到達の値％）、avgN[c][hH][wW][f]=平均（N世界、c=手順の持ち越し、h=先読み、w=幅、f=半減なし）。"""
import argparse, json, re, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import make_goal, own_turn
from dmsim.play_api import global_turns
from dmsim.search.api import fair_reach, fair_reach_avg, fair_reach_dist

OUT = Path("logs/budget/worldavg.jsonl")
_R = {}


def arm_kw(arm):
    if arm == "base" or arm.startswith("vote"):
        m = re.fullmatch(r"(?:base|vote(\d+))(?:h(\d+))?", arm)
        return "vote", {"n_det": int(m[1] or 1), "width": 180, "horizon": int(m[2] or 2), "chance_k": 0}
    if arm == "k3":      # 2026-12-22 の既定（次に引く1枚だけを3種に分ける、PR #941）
        return "vote", {"chance_k": 3, "width": 60, "horizon": 2}
    m = re.fullmatch(r"k(\d+)w(\d+)h(\d+)", arm)      # k3w120h1 = 2026-12-22 の既定（PR #946・#948）
    if m:
        return "vote", {"chance_k": int(m[1]), "width": int(m[2]), "horizon": int(m[3])}
    m = re.fullmatch(r"dist(\d+)(c?)(?:h(\d+))?(?:w(\d+))?(?:e(\d+))?", arm)
    if m:
        return "dist", {"branches": int(m[1]), "commit": bool(m[2]), "horizon": int(m[3] or 2), "width": int(m[4] or 60), "late": int(m[5] or 100) / 100}
    m = re.fullmatch(r"avg(\d+)(c?)(?:h(\d+))?(?:w(\d+))?(f?)", arm)
    return "avg", {"worlds": int(m[1]), "commit": bool(m[2]), "horizon": int(m[3] or 2), "width": int(m[4] or 60), "halving": not m[5]}


def one(a):
    deck, entry, arm, sd = a
    rules = _R.setdefault("r", None) or _R.update(r=load_rules()) or _R["r"]
    goal = make_goal(L.load(entry), global_turns(4), fill_any=True, rules=rules)
    e = Engine.new_game(rules, [load_deck(f"data/decks/{deck}.yaml"), ["T001"] * 40], sd, sd % 2)
    kind, kw = arm_kw(arm)
    t = time.process_time()
    f = {"vote": lambda *x, **y: fair_reach(*x, "beam", mode="vote", **y), "avg": fair_reach_avg, "dist": fair_reach_dist}[kind]
    r = f(e, goal, max_turn=global_turns(4), seed=sd, **kw)
    fin = r.get("engine") or r.get("last")
    return {"deck": deck, "entry": entry, "arm": arm, "seed": sd, "reached": r["reached"], "own_turn": own_turn(r["turn"], sd % 2 == 0) if r["reached"] else None,
            "frac": round(goal.fraction(fin), 3), "nodes": r["nodes"], "searches": r.get("searches"), "kept": r.get("kept"), "cpu": round(time.process_time() - t, 2)}


def table(rows, pairs, arms, seeds):
    by = {(r["deck"], r["arm"], r["seed"]): r for r in rows}
    for deck, _ in pairs:
        for arm in arms:
            rs = [by[(deck, arm, s)] for s in seeds if (deck, arm, s) in by]
            if not rs:
                continue
            ref = [(by[(deck, arms[0], r["seed"])]["reached"], r["reached"]) for r in rs if (deck, arms[0], r["seed"]) in by]
            n = len(rs)
            print(f"{deck} {arm}: 到達 {sum(r['reached'] for r in rs)}/{n} CPU秒/局 {sum(r['cpu'] for r in rs)/n:.1f} 充足率 {sum(r['frac'] for r in rs)/n:.2f} "
                  f"対{arms[0]} +{sum(b and not a for a, b in ref)}/-{sum(a and not b for a, b in ref)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True, help="デッキ:入口 をカンマ区切り")
    ap.add_argument("--arms", required=True)
    ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--first-seed", type=int, default=300)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--table", action="store_true", help="測らずに表だけ出す")
    a = ap.parse_args()
    pairs = [tuple(p.split(":")) for p in a.pairs.split(",")]
    arms, seeds = a.arms.split(","), range(a.first_seed, a.first_seed + a.seeds)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(x) for x in OUT.read_text().splitlines()] if OUT.exists() else []
    done = {(r["deck"], r["entry"], r["arm"], r["seed"]) for r in rows}
    todo = [(d, e, arm, s) for s in seeds for d, e in pairs for arm in arms if (d, e, arm, s) not in done]
    if not a.table and todo:
        load_rules()
        with Pool(a.workers) as p, OUT.open("a") as f:
            for r in p.imap_unordered(one, todo, chunksize=1):
                rows.append(r); f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
    table(rows, pairs, arms, seeds)


if __name__ == "__main__":
    main()
