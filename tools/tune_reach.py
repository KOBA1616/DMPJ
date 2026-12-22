"""公平 M 到達探索(fair_reach)のノブを自己対戦の測定で自動調整する((1+λ)、同一シード比較、続きから再開できる)。
  python tools/tune_reach.py --out /mnt/project-files/tune/reach.jsonl --gens 6 --lam 3
測定の単位は (設定, デッキ, 20局チャンク)。済んだ単位は out に1行ずつ追記し、再実行時は読み飛ばす(途中で止まっても続きから)。
目的: 3デッキ(configs/target_decks.yaml)の4T以内M到達率の平均。CPU秒が基準の1.25倍を超える設定は不採用(同じ時間予算)。"""
import argparse, json, random, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import MinimalGoal
from dmsim.play_api import global_turns
from dmsim.search.api import fair_reach

DECKS = {"saga_user_v1": "saga", "jashin_abyss_user1": "auto/jashin_part_a_w1", "jashin_abyss_user2": "auto/jashin_part_a_w2"}
SPACE = {"width": [60, 90, 110, 120, 180, 240, 300], "max_cands": [4, 6, 8, 10, 12], "n_det": [1, 2, 3, 4], "chance_k": [0, 3, 6], "widths": [[], [60, 180], [30, 90, 270]], "horizon": [1, 2, 3], "vote": ["count", "reached", "speed"]}
GRID = [{"n_det": 3, "width": 60}, {"n_det": 2, "width": 90}, {"n_det": 6, "width": 30}, {"chance_k": 3, "width": 60}, {"chance_k": 6, "width": 30},
        {"widths": [60, 180]}, {"max_cands": 10, "width": 110},
        {"horizon": 1, "width": 540}, {"horizon": 1, "n_det": 3, "width": 180}, {"horizon": 1, "max_cands": 10, "width": 330}]
BASE = {"chance_k": 0, "widths": [], "max_cands": 6, "width": 180, "n_det": 1, "horizon": 2, "vote": "count"}


def _one(a):
    deck, sd, cfg = a
    rules = load_rules(); goal = MinimalGoal(L.load(DECKS[deck]), True)
    e = Engine.new_game(rules, [load_deck(f"data/decks/{deck}.yaml"), ["T001"] * 40], sd, sd % 2)
    t = time.time()
    c = {**cfg, "widths": tuple(cfg.get("widths", ()))}
    r = fair_reach(e, goal, "beam", max_turn=global_turns(4), seed=sd, **c)
    return int(r["reached"]), time.time() - t


def key(cfg):
    return json.dumps(cfg, sort_keys=True)


def measure(cfg, chunks, out, done, pool):
    for deck in DECKS:
        for ch in chunks:
            k = (key(cfg), deck, ch)
            if k in done:
                continue
            res = pool.map(_one, [(deck, sd, cfg) for sd in range(100 + 20 * ch, 120 + 20 * ch)], chunksize=1)
            row = {"cfg": cfg, "deck": deck, "chunk": ch, "reached": sum(r for r, _ in res), "n": len(res), "cpu": round(sum(s for _, s in res), 1)}
            done[k] = row
            with open(out, "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    rows = [done[(key(cfg), d, c)] for d in DECKS for c in chunks]
    return sum(r["reached"] for r in rows) / sum(r["n"] for r in rows), sum(r["cpu"] for r in rows)


def mutate(cfg, rng):
    c = dict(cfg)
    for name in rng.sample(sorted(SPACE), 2):
        c[name] = rng.choice(SPACE[name])
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/mnt/project-files/tune/reach.jsonl"); ap.add_argument("--gens", type=int, default=6)
    ap.add_argument("--lam", type=int, default=3); ap.add_argument("--chunks", type=int, default=1); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--cpu-ratio", type=float, default=1.25)
    a = ap.parse_args()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if Path(a.out).exists():
        for ln in open(a.out):
            r = json.loads(ln); done[(key(r["cfg"]), r["deck"], r["chunk"])] = r
    rng = random.Random(a.seed); chunks = list(range(a.chunks))
    with Pool(a.workers) as pool:
        best = dict(BASE); bs, bcpu = measure(best, chunks, a.out, done, pool); base_cpu = bcpu
        print(f"base {best} {bs:.3f} cpu {bcpu:.0f}", flush=True)
        for g in GRID:   # 決まった比較(決定化数×幅・分布・段階的拡幅)を先に全部測る
            c = {**BASE, **g}
            s, cpu = measure(c, chunks, a.out, done, pool)
            ok = cpu <= base_cpu * a.cpu_ratio
            print(f"grid {g} {s:.3f} cpu {cpu:.0f}{'' if ok else ' (予算超過)'}", flush=True)
            if ok and s > bs:
                best, bs = c, s
        for g in range(a.gens):
            for _ in range(a.lam):
                c = mutate(best, rng)
                s, cpu = measure(c, chunks, a.out, done, pool)
                ok = cpu <= base_cpu * a.cpu_ratio
                print(f"gen{g} {c} {s:.3f} cpu {cpu:.0f}{'' if ok else ' (予算超過)'}", flush=True)
                if ok and s > bs:
                    best, bs = c, s
            print(f"gen{g} best {best} {bs:.3f}", flush=True)
        # 採用候補は別チャンク(確認用シード)で元の既定と比べ直す
        conf = [a.chunks]
        s0, _ = measure(BASE, conf, a.out, done, pool); s1, _ = measure(best, conf, a.out, done, pool)
        print(f"confirm base {s0:.3f} best {best} {s1:.3f}", flush=True)

main()
