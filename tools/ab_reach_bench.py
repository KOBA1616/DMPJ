"""AB-MCTS 風到達探索(search/abreach.py)と層ビーム(reach_target)を、同じ局・同じ時間予算で比べる(試作の測定)。
  python tools/run_quiet.py -- python tools/ab_reach_bench.py --entry auto/jashin_ore_deckout --deck data/decks/jashin_abyss_user1.yaml --seeds 8 --width 100 --fill-any
ビームを先に回し、その所要秒を AB の予算にする(AB は max_nodes を大きくして秒で切る)。山札の真の順を見る試験モード(reach_bound と同じ)。"""
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import MinimalGoal, own_turn
from dmsim.search.api import reach_target, reach_target_ab
from dmsim.play_api import global_turns  # noqa: E402


def _one(a):
    entry, deckp, sd, width, mt, fill, sec_mult, abseed, sigma = a
    rules = load_rules(); ls = L.load(entry)
    if deckp:
        from dmsim.cards.decks import load_deck
        deck = load_deck(deckp)
    else:
        deck = L.deck_of(ls)
    goal = MinimalGoal(ls, fill)
    first = sd % 2 == 0
    mk = lambda: Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
    t = time.time(); r = reach_target(mk(), {}, 0, width=width, max_turn=global_turns(mt), goal=goal); tb = time.time() - t
    t = time.time(); q = reach_target_ab(mk(), {}, 0, max_nodes=10**9, max_sec=max(tb * sec_mult, 1.0), max_turn=global_turns(mt), goal=goal, seed=abseed, sigma=sigma); ta = time.time() - t
    f = lambda x: own_turn(x.turn, first) if x.reached else None
    return {"seed": sd, "beam": [r.reached, f(r), round(r.best_fraction, 2), r.nodes, round(tb, 1)], "ab": [q.reached, f(q), round(q.best_fraction, 2), q.nodes, round(ta, 1)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", required=True); ap.add_argument("--deck"); ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--width", type=int, default=100); ap.add_argument("--max-own-turn", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--fill-any", action="store_true")
    ap.add_argument("--sec-mult", type=float, default=1.0); ap.add_argument("--ab-seed", type=int, default=0); ap.add_argument("--sigma", type=float, default=0.25)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    with Pool(a.workers) as p:
        rows = p.map(_one, [(a.entry, a.deck, sd, a.width, a.max_own_turn, a.fill_any, a.sec_mult, a.ab_seed, a.sigma) for sd in range(1, a.seeds + 1)], chunksize=1)
    Path("logs/ab_reach").mkdir(parents=True, exist_ok=True)
    name = (a.entry.replace("/", "_") + "_" + Path(a.deck or "x").stem + a.tag)
    Path(f"logs/ab_reach/{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    for k in ("beam", "ab"):
        n = sum(r[k][0] for r in rows); w4 = sum(1 for r in rows if r[k][0] and r[k][1] <= 4)
        print(f"{name} {k}: 到達 {n}/{len(rows)} (4T以内 {w4}) 平均最大充足 {sum(r[k][2] for r in rows)/len(rows):.2f} 平均秒 {sum(r[k][4] for r in rows)/len(rows):.1f} 平均ノード {sum(r[k][3] for r in rows)//len(rows)}")
main()
