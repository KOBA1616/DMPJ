"""到達局（reach_bound の games jsonl）から経路を作って data/loops/route/<名前>.yaml に書き、FAIR（山札を見ない）で M 到達率を測り比べる。
  python tools/run_quiet.py -- python tools/route_from_games.py --entry auto/jashin_ore_deckout --games logs/reach_bound/games_X.jsonl --deck data/decks/jashin_abyss_user1.yaml --seeds 24 [--measure]
名前は obs_<入口>_<デッキ>。経路なし(--no-route)と、経路ありを同じ seeds で測る。"""
import argparse, json, sys
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.discovery import gameroute as G
from dmsim.eval import loop_entry as L, reach_bound as RB, scorecard as SC
from dmsim.search.api import route_goal as RG

def _run(x):
    from dmsim.eval import assemble as AS
    from dmsim.search.api import route_goal as RG
    entry, deck, sd, mt, budget, rt = x
    rules = load_rules(); ls = L.load(entry)
    r = AS.run_one(rules, ls, sd, deck=deck, max_turn=mt, budget=budget, opp_level=1, route=rt, route_opts=RG.route_opts() if rt else None, fill_any=True)
    r.pop("res", None)
    return r

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", required=True); ap.add_argument("--games", required=True); ap.add_argument("--deck", required=True)
    ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--measure", action="store_true"); ap.add_argument("--budget", type=int, default=200)
    ap.add_argument("--max-turn", type=int, default=4); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--only", choices=["base", "route"])
    a = ap.parse_args()
    rules = load_rules(); ls = L.load(a.entry); deck = load_deck(a.deck)
    games = RB.load_games(a.games)
    name = "obs_" + SC.auto_route_name(a.entry, deck)[5:]
    route = G.route_from_games(rules, games, ls, name, entry=a.entry)
    RG.ROUTE_DIR.mkdir(parents=True, exist_ok=True)
    (RG.ROUTE_DIR / f"{name}.yaml").write_text(yaml.safe_dump(route, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print("route", name, "段", len(route["stages"]) - 1, "局", len(games))
    if not a.measure:
        return
    from multiprocessing import Pool
    from dmsim.eval import assemble as AS
    out = {}
    for label, rt in (("base", None), ("route", name)):
        if a.only and a.only != label: continue
        with Pool(a.workers) as p:
            rows = p.map(_run, [(a.entry, list(deck), sd, a.max_turn, a.budget, rt) for sd in range(1, a.seeds + 1)], chunksize=1)
        ts = [r["entry_turn"] for r in rows]
        out[label] = {"n": len(rows), "entry_reach": sum(t is not None for t in ts) / len(ts), "entry_within4": sum(t is not None and t <= 4 for t in ts) / len(ts),
                      "entry_turns": ts, "kill": sum(bool(r["verdict"] and getattr(r["verdict"], "win", False)) for r in rows)}
        print(label, json.dumps({k: v for k, v in out[label].items()}, ensure_ascii=False), flush=True)
    Path("logs").mkdir(exist_ok=True)
    Path(f"logs/route_from_games_{name}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
main()
