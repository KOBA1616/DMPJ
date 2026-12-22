"""探索の予算配分の比較（同じ局・同じ入口で、公平/山札可視の M 到達率と所要秒を出す）。
  python tools/run_quiet.py -- python tools/budget_bench.py --deck jashin_abyss_user1 --entry auto/jashin_part_a_w1 --mode fair --chance-k 3 --width 120 --horizon 1 --seeds 24
mode=fair: fair_reach(分布の種類数 chance_k（0 なら決定化数 n_det）× 幅 width × 先読み horizon)。mode=cheat: reach_target(幅 width, 山札可視)。
入口は MinimalGoal(fill_any)。自分の4T打ち切り。結果は logs/budget/<tag>.json に全行を保存する。"""
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# 分布で持つ探索: --chance-k 3 --width 60（3種×幅60）。段階的な拡幅: --widths 30,90,270。手の上限: --max-cands 4
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import make_goal, own_turn
from dmsim.play_api import global_turns
from dmsim.search.api import fair_reach, reach_target


def _one(a):
    deckn, entry, sd, mode, mt, nd, width, hz, strat, ck, wds, mc, sw, caps = a
    rules = load_rules(); ls = L.load(entry)
    deck = load_deck(f"data/decks/{deckn}.yaml"); first = sd % 2 == 0
    # --schedule-w>0: Mから逆算したターンごとの中間目標で導く（plan.backward。到達の判定は MinimalGoal と同じ）
    goal = make_goal(ls, global_turns(mt), fill_any=True, schedule_w=sw, caps=caps, rules=rules)
    e = Engine.new_game(rules, [deck, ["T001"] * 40], sd, sd % 2)
    t = time.time()
    if mode == "cheat":
        r = reach_target(e, {}, 0, width=width, max_turn=global_turns(mt), goal=goal, settled=True, max_cands=mc)
        ok, tu, nodes = r.reached, r.turn, r.nodes
    else:
        r = fair_reach(e, goal, strat, n_det=nd, width=width, horizon=hz, max_turn=global_turns(mt), seed=sd, chance_k=ck, widths=wds, max_cands=mc)
        ok, tu, nodes = r["reached"], r["turn"], r["nodes"]
    return {"seed": sd, "reached": bool(ok), "own_turn": own_turn(tu, first) if ok else None, "nodes": nodes, "sec": round(time.time() - t, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True); ap.add_argument("--entry", required=True)
    ap.add_argument("--mode", default="fair"); ap.add_argument("--seeds", type=int, default=24); ap.add_argument("--first-seed", type=int, default=100)
    ap.add_argument("--n-det", type=int, default=1); ap.add_argument("--width", type=int, default=120); ap.add_argument("--horizon", type=int, default=1)
    ap.add_argument("--strategy", default="beam"); ap.add_argument("--max-own-turn", type=int, default=4); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--chance-k", type=int, default=3, help="分布で持つ探索: 次に引く札の種類を多い順に k 種で分岐（既定3、fair_reach と同じ。0=決定化 n_det 本）")
    ap.add_argument("--widths", default="", help="段階的な拡幅。例 30,90,270（空=--width だけ）")
    ap.add_argument("--max-cands", type=int, default=6, help="1局面で試す手の上限")
    ap.add_argument("--schedule-w", type=float, default=0.0, help="0=従来。>0 で逆算の中間目標(ScheduleGoal)の重み")
    ap.add_argument("--caps", default="", help="中間目標の1ターンに増やせる枚数 例 graveyard=2,bz=1")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    caps = {k: int(v) for k, v in (x.split("=") for x in a.caps.split(",") if x)}
    wds = tuple(int(x) for x in a.widths.split(",") if x)
    args = [(a.deck, a.entry, sd, a.mode, a.max_own_turn, a.n_det, a.width, a.horizon, a.strategy, a.chance_k, wds, a.max_cands, a.schedule_w, caps) for sd in range(a.first_seed, a.first_seed + a.seeds)]
    t = time.time()
    with Pool(a.workers) as p:
        rows = p.map(_one, args, chunksize=1)
    wall = time.time() - t
    n = sum(r["reached"] for r in rows); cpu = sum(r["sec"] for r in rows)
    tag = a.tag or f"{a.deck}-{a.mode}-d{a.n_det}w{a.width}h{a.horizon}" + (f"-k{a.chance_k}" if a.chance_k else "") + (f"-ws{a.widths.replace(',', '_')}" if a.widths else "") + (f"-c{a.max_cands}" if a.max_cands != 6 else "") + (f"-sw{a.schedule_w:g}" if a.schedule_w else "")
    Path("logs/budget").mkdir(parents=True, exist_ok=True)
    Path(f"logs/budget/{tag}.json").write_text(json.dumps({"args": vars(a), "rows": rows}, ensure_ascii=False))
    print(f"{tag}: 4T以内到達 {n}/{len(rows)} ({n/len(rows):.0%}) CPU秒/局 {cpu/len(rows):.1f} 壁時計 {wall:.0f}s")

main()
