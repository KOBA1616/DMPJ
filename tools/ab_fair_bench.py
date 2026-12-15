"""公平探索(決定化+多数決)での M 到達: 層ビーム vs AB。局ごとに両方を回し、到達率・自分のターン・ノード・秒を出す。
  python tools/ab_fair_bench.py --entry auto/jashin_ore_deckout --deck data/decks/jashin_abyss_user1.yaml --seeds 8 --fill-any"""
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import MinimalGoal, own_turn
from dmsim.search.api import fair_reach
from dmsim.play_api import global_turns  # noqa: E402

def _one(a):
    entry, deckp, sd, mt, fill, n_det, nodes, width, hz = a
    rules = load_rules(); ls = L.load(entry)
    if deckp:
        from dmsim.cards.decks import load_deck; deck = load_deck(deckp)
    else: deck = L.deck_of(ls)
    goal = MinimalGoal(ls, fill); first = sd % 2 == 0; out = {"seed": sd}
    for st in ("beam", "ab"):
        e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
        t = time.time(); r = fair_reach(e, goal, st, n_det=n_det, nodes=nodes, width=width, horizon=hz, max_turn=global_turns(mt), seed=sd)
        out[st] = [r["reached"], own_turn(r["turn"], first) if r["reached"] else None, r["nodes"], round(time.time() - t, 1)]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", required=True); ap.add_argument("--deck"); ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--max-own-turn", type=int, default=4); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--fill-any", action="store_true")
    ap.add_argument("--n-det", type=int, default=4); ap.add_argument("--nodes", type=int, default=300); ap.add_argument("--width", type=int, default=8)
    ap.add_argument("--horizon", type=int, default=2); ap.add_argument("--tag", default="")
    a = ap.parse_args()
    with Pool(a.workers) as p:
        rows = p.map(_one, [(a.entry, a.deck, sd, a.max_own_turn, a.fill_any, a.n_det, a.nodes, a.width, a.horizon) for sd in range(1, a.seeds + 1)], chunksize=1)
    Path("logs/ab_reach").mkdir(parents=True, exist_ok=True)
    name = "fair_" + a.entry.replace("/", "_") + "_" + Path(a.deck or "x").stem + a.tag
    Path(f"logs/ab_reach/{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    for k in ("beam", "ab"):
        print(f"{name} {k}: 到達 {sum(r[k][0] for r in rows)}/{len(rows)} 平均ノード {sum(r[k][2] for r in rows)//len(rows)} 平均秒 {sum(r[k][3] for r in rows)/len(rows):.1f}")
main()
