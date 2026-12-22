"""公平 M 到達探索（fair_reach）の設定どうしを、同じ局（同じ seed）の対で比べる（2026-12-22）。
  python tools/run_quiet.py -- python tools/fair_reach_pairs.py --deck jashin_abyss_user1 --entries auto/jashin_part_a,auto/jashin_part_a_w1,auto/jashin_part_a_w2 \
      --configs h1w120:horizon=1,width=120 h2w60:horizon=2,width=60 --seeds 100 --first-seed 200
到達率だけでなく、届いた局・入口・着いたターン・残りマナ・周を始められるか（reach_bound.loop_ready、証明書の起点とエンジンの合法手で判定）を局ごとに残し、
設定の対ごとに入れ替わり（片方だけ届いた局）を数える。結果は logs/pairs/<tag>.json（全行）。入口は渡したものだけを見る（見かけのループは渡さない）。"""
import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.cards.decks import load_deck  # noqa: E402
from dmsim.engine import Engine  # noqa: E402
from dmsim.eval import loop_entry as L  # noqa: E402
from dmsim.eval.goal import entry_certs  # noqa: E402
from dmsim.eval.reach_bound import AnyGoal, MinimalGoal, loop_ready, own_turn  # noqa: E402
from dmsim.play_api import global_turns  # noqa: E402
from dmsim.search.api import fair_reach  # noqa: E402


def _parse_cfg(s: str) -> tuple[str, dict]:
    name, _, kv = s.partition(":")
    cfg = {}
    for item in filter(None, kv.split(",")):
        k, v = item.split("=")
        cfg[k] = int(v)
    return name, cfg


def _one(a):
    deck, entries, sd, mt, cfg = a
    rules = load_rules()
    lss = [L.load(n) for n in entries]
    goal = AnyGoal([MinimalGoal(ls, True) for ls in lss])
    certs = entry_certs(entries)
    first = sd % 2 == 0
    e = Engine.new_game(rules, [load_deck(f"data/decks/{deck}.yaml"), ["T001"] * 40], sd, sd % 2)
    t = time.time()
    r = fair_reach(e, goal, "beam", max_turn=global_turns(mt), seed=sd, **cfg)
    row = {"seed": sd, "reached": bool(r["reached"]), "sec": round(time.time() - t, 1), "nodes": r["nodes"]}
    if r["reached"]:
        eng = r["engine"]
        q = next(i for i, g in enumerate(goal.goals) if g.met(eng))
        mana = eng.zlist("mana", 0)
        untapped = sum(1 for c in mana if not eng.s.cards[c].tapped) if mana and hasattr(eng.s.cards[mana[0]], "tapped") else None
        deadline = 2 * mt - (1 if first else 0)
        rd = loop_ready(eng, certs.get(entries[q]), set(L.core_ids(lss[q])), deadline_turn=deadline)
        row.update(entry=entries[q], own_turn=own_turn(eng.s.turn, first), mana=len(mana), mana_untapped=untapped,
                   hand=len(eng.zlist("hand", 0)), ready=rd["why"], ready_turn=None if rd["turn"] is None else own_turn(rd["turn"], first))
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True)
    ap.add_argument("--entries", required=True, help="カンマ区切りの入口名（data/loops/entry 以下）")
    ap.add_argument("--configs", nargs="+", required=True, help="名前:キー=値,... 例 h1w120:horizon=1,width=120")
    ap.add_argument("--seeds", type=int, default=100)
    ap.add_argument("--first-seed", type=int, default=200)
    ap.add_argument("--max-own-turn", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    entries = [x for x in a.entries.split(",") if x]
    seeds = list(range(a.first_seed, a.first_seed + a.seeds))
    out_dir = Path("logs/pairs")
    out_dir.mkdir(parents=True, exist_ok=True)
    res = {}
    for spec in a.configs:
        name, cfg = _parse_cfg(spec)
        path = out_dir / f"{a.tag or a.deck}-{name}.json"
        if path.exists():   # 続きから: 測り終えた設定は読み直す
            res[name] = json.loads(path.read_text())["rows"]
        else:
            with Pool(a.workers) as p:
                rows = p.map(_one, [(a.deck, entries, sd, a.max_own_turn, cfg) for sd in seeds], chunksize=1)
            path.write_text(json.dumps({"deck": a.deck, "entries": entries, "cfg": cfg, "seeds": [seeds[0], seeds[-1]], "rows": rows}, ensure_ascii=False))
            res[name] = rows
        rows = res[name]
        n = sum(r["reached"] for r in rows)
        ready = sum(1 for r in rows if r["reached"] and r.get("ready_turn") is not None and r["ready_turn"] <= a.max_own_turn)
        print(f"{a.deck} {name}: M {n}/{len(rows)} 周を始められる {ready} CPU秒/局 {sum(r['sec'] for r in rows) / len(rows):.1f}", flush=True)
    names = list(res)
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            rx = {r["seed"]: r["reached"] for r in res[x]}
            ry = {r["seed"]: r["reached"] for r in res[y]}
            only_x = sorted(s for s in rx if rx[s] and not ry.get(s))
            only_y = sorted(s for s in ry if ry[s] and not rx.get(s))
            both = sum(1 for s in rx if rx[s] and ry.get(s))
            print(f"  {x} 対 {y}: 両方 {both}、{x}だけ {len(only_x)} {only_x[:12]}、{y}だけ {len(only_y)} {only_y[:12]}", flush=True)


if __name__ == "__main__":
    main()
