"""入口 M の述語を1つずつ単独の目標にして、通常の開幕からの最速到達(山札の真の順を見る試験モード)を測る。
どの部品が遅いか(M全体が届かない原因の切り分け)を見る。  python tools/reach_parts.py --entries saga_v1 --seeds 30 --width 100"""
import argparse, json, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.engine import Engine
from dmsim.eval import loop_entry as L
from dmsim.eval.reach_bound import MinimalGoal, own_turn
from dmsim.search.api import reach_target
from dmsim.play_api import global_turns  # noqa: E402

def _one(a):
    entry, idx, sd, width, mt = a
    ls = L.load(entry); g = MinimalGoal(ls); g.preds = [g.preds[idx]]
    fp = sd % 2
    e = Engine.new_game(load_rules(), [L.deck_of(ls), ["T001"] * 40], sd, fp)
    r = reach_target(e, {}, 0, width=width, max_turn=global_turns(mt), goal=g)
    return own_turn(r.turn, fp == 0) if r.reached else None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--entries", nargs="+", required=True)
    ap.add_argument("--seeds", type=int, default=30); ap.add_argument("--width", type=int, default=100); ap.add_argument("--max-own-turn", type=int, default=4)
    a = ap.parse_args()
    for entry in a.entries:
        ls = L.load(entry)
        for i, p in enumerate(MinimalGoal(ls).preds):
            with Pool(4) as pool:
                ts = pool.map(_one, [(entry, i, sd, a.width, a.max_own_turn) for sd in range(1, a.seeds + 1)], chunksize=1)
            c = Counter(t for t in ts if t)
            print(entry, f"[{p.zone} {p.match} x{p.n}]", "到達", f"{sum(c.values())}/{a.seeds}", "ターン別", sorted(c.items()), flush=True)
main()
