"""登録簿の全コンボのキル率(3〜4T)を、日次の成績表と同じ経路(scorecard→measure_deck、max_turn=4)で測って15%と比べる。
  python tools/run_quiet.py -- python tools/kill_rate_all.py --games 24
結果は logs/kill_rate_all.json に全文、画面には表だけ。"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim import load_rules
from dmsim.base import registry
from dmsim.eval import scorecard as SC

TARGET = 0.15


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--games", type=int, default=24); ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    rules = load_rules(); out = {}
    for row in registry.entries():
        cid = row["id"]
        if a.only and cid not in a.only:
            continue
        t = time.time()
        try:
            r = SC.scorecard(rules, cid, range(1, a.games + 1), max_turn=4)
        except Exception as e:   # 入口の無い型など
            out[cid] = {"error": repr(e)[:200]}; print(cid, "ERR", repr(e)[:120], flush=True); continue
        out[cid] = r
        keys = {k: r.get(k) for k in ("n", "entry_reach", "kill_rate", "kill_rate_34", "stage1", "stage2") if k in r}
        print(cid, keys or {k: v for k, v in r.items() if isinstance(v, (int, float))}, f"{time.time()-t:.0f}s", flush=True)
    Path("logs").mkdir(exist_ok=True)
    Path("logs/kill_rate_all.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))


main()
