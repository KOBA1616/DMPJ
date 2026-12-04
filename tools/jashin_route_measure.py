"""経路の段（大局観）あり・なしで、通常開幕・公平探索から jashin_ore_deckout の入口への到達を測る（eval.api.measure_assembly）。
  python tools/run_quiet.py -- python tools/jashin_route_measure.py --seeds 8 --max-turn 6
デッキは koba 指定（2026-12-02）: 中核6種各4＋マーダン=ロウ・邪侵入・愛・爆・発・アビスベル=ジャシン帝(4コスト) 各4。"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.eval.api import measure_assembly

CORE = ["dm25sd1-001", "dm20-013", "dm26ex1-018", "dm25sd1-003", "dm26ex2-pr004", "dm25rp4-066"]
ROUTE = ["dm26sd1-m005", "dm25sd1-010", "dm25ex3-044", "dm26sd1-m004"]
ap = argparse.ArgumentParser()
ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--max-turn", type=int, default=6)
ap.add_argument("--budget", type=int, default=200); ap.add_argument("--entry", default="auto/jashin_ore_deckout"); ap.add_argument("--mult", type=float, default=None); ap.add_argument("--opp", type=int, default=1); ap.add_argument("--route", default="jashin_ore_deckout_chain")
a = ap.parse_args()
rules = load_rules()
deck = [c for c in CORE + ROUTE for _ in range(4)]
out = {}
for name, route in (("なし", None), ("経路の段", a.route)):
    t0 = time.time()
    rows = measure_assembly(rules, a.entry, deck, range(1, a.seeds + 1), max_turn=a.max_turn, budget=a.budget,
                            route=route, route_log=a.route, route_opts=({"mult": a.mult} if a.mult and route else None), opp_level=a.opp)
    out[name] = rows
    ent = [r["entry_turn"] for r in rows]
    print(f"== {name}: 入口到達 {sum(x is not None for x in ent)}/{len(rows)} ターン{ent} 段{[r['stage_turn'] for r in rows]} "
          f"段2 {sum(bool(r['stage2']) for r in rows)} 勝ち{[r['win_turn'] for r in rows]} {time.time()-t0:.0f}s", flush=True)
Path("logs").mkdir(exist_ok=True)
Path("logs/jashin_route_measure.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
