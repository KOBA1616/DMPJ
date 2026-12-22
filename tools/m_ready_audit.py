"""M に「着いた」局のうち、実際に周を始められる局を数える（2026-12-22）。
到達探索（公平 fair_reach、または山札可視 reach_target）は今の判定（盤面だけ）のまま回し、着いた局面ごとに
eval.reach_bound.loop_ready で「同じターンに始められる（now）／パスして自分の次のターンに始められる（next）／締め切りまでに始められない」を分ける。
入口は保存済みの公平基準値（data/results/daily_kill_fair-*.jsonl、PR #920）の basis と同じ並び（山札の指紋で引く）。

  python tools/m_ready_audit.py [--decks saga_user_v1,...] [--info fair|cheat] [--seeds 101-124] [--n 1] [--workers 4]
結果は data/results/m_ready_audit-<info>-<deck>.jsonl（1局1行）と、最後に要約を1行ずつ表示する。"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DECKS = ["saga_user_v1", "jashin_abyss_user1", "jashin_abyss_user2"]


def baseline_entries(deck: list[str]) -> list[str]:
    h = hashlib.md5(",".join(sorted(deck)).encode()).hexdigest()[:10]
    for p in sorted((ROOT / "data/results").glob("daily_kill_fair-*.jsonl")):
        b = json.loads(p.open().readline())
        if b.get("deck") == h:
            return list(b["entries"])
    raise SystemExit(f"公平基準値に山札 {h} の行が無い")


def one(args):
    deck_name, sd, info, n, width = args
    from dmsim.cards.decks import load_deck
    from dmsim.discovery.killrate import auto_entries
    from dmsim.engine import Engine
    from dmsim.eval import goal as G
    from dmsim.eval import loop_entry as L
    from dmsim.eval.reach_bound import loop_ready
    from dmsim.play_api import global_turns
    from dmsim.search.api import fair_reach, own_turn, reach_target, resistance
    sys.path.insert(0, str(ROOT / "tests"))
    from _conv_cache import full_rules
    rules = full_rules()
    deck = list(load_deck(str(ROOT / "data/decks" / f"{deck_name}.yaml")))
    entries = baseline_entries(deck)
    certs = {k: v for k, v in auto_entries().items() if v}
    lss, goal = G.entry_goals(entries, certs=certs)
    opp, odeck = resistance(1)
    fp = sd % 2
    first = fp == 0
    e = Engine.new_game(rules, [deck, list(odeck)], sd, fp)
    if opp is not None:
        opp.setup(e)
    pol = opp.policy if opp is not None else None
    t0 = time.time()
    if info == "fair":
        r = fair_reach(e, goal, "beam", n_det=1, me=0, max_turn=global_turns(4), seed=sd, opp_policy=pol)
        reached, eng = r["reached"], r.get("engine")
    else:
        r = reach_target(e, {}, 0, width=width, max_turn=global_turns(4), goal=goal, opp_policy=pol, settled=True)
        reached, eng = r.reached, r.engine
    row = {"deck": deck_name, "seed": sd, "first": first, "reached": bool(reached), "secs": round(time.time() - t0, 1)}
    if not reached:
        return row
    deadline = 7 if first else 8   # 自分の4ターン目の通しターン
    row["m_turn"] = own_turn(eng, 0)
    met = [(lab, ls) for lab, ls, g in zip(entries, lss, goal.goals) if g.met(eng)]
    row["met"] = [lab for lab, _ in met]
    best = None
    for lab, ls in met:
        rd = loop_ready(eng, certs.get(lab), set(L.core_ids(ls)), n=n, deadline_turn=deadline)
        row.setdefault("ready_by", {})[lab] = rd["why"]
        if rd["turn"] is not None and (best is None or rd["turn"] < best[0]):
            best = (rd["turn"], lab, rd["why"])
    row["ready"] = best is not None
    if best:
        row["ready_turn"] = own_turn(eng, 0) + (best[0] - eng.s.turn) // 2
        row["ready_variant"], row["ready_why"] = best[1], best[2]
    row["my_mana_untapped"] = sum(1 for c in eng.zlist("mana", 0) if not eng.s.cards[c].tapped)
    row["my_mana"] = len(eng.zlist("mana", 0))
    return row


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--decks", default=",".join(DECKS))
    ap.add_argument("--info", default="fair", choices=["fair", "cheat"])
    ap.add_argument("--seeds", default="101-124")
    ap.add_argument("--n", type=int, default=0, help="起点に加えて周の最初の何手（証明書の記録）を打てるか見るか（0=起点だけ。負=最初の周の全部）")
    ap.add_argument("--width", type=int, default=300, help="cheat の幅")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    lo, hi = (int(x) for x in a.seeds.split("-"))
    from multiprocessing import Pool
    jobs = [(d, sd, a.info, a.n, a.width) for d in a.decks.split(",") for sd in range(lo, hi + 1)]
    out: dict[str, list] = {}
    with Pool(a.workers) as pool:
        for row in pool.imap_unordered(one, jobs):
            out.setdefault(row["deck"], []).append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    for d, rows in out.items():
        rows.sort(key=lambda r: r["seed"])
        p = ROOT / "data/results" / f"m_ready_audit-{a.info}-{d}.jsonl"
        p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        reached = [r for r in rows if r["reached"]]
        ready = [r for r in reached if r.get("ready")]
        print(json.dumps({"deck": d, "info": a.info, "n": len(rows), "reached_board": len(reached), "ready": len(ready),
                          "ready_now": sum(r.get("ready_why") in ("now", "no_cert") for r in ready), "ready_next": sum(r.get("ready_why") == "next" for r in ready),
                          "not_ready": [r["seed"] for r in reached if not r.get("ready")], "path": str(p.relative_to(ROOT))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
