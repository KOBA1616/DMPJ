"""登録簿の全ループ（日次発見分を含む）から新規デッキを自動で組み、4T打ち切りで M到達率とキル率を測って順位づけし、上位を data/decks/auto/ に残す。
  python tools/auto_deck.py [--entries auto/jashin_part_a_w1 ...] [--screen-n 20] [--screen-width 40] [--top 2] [--confirm-games 24] [--workers 4]
既存デッキ（指定デッキ・basebuild_*）は書き換えない。部品: dmsim/discovery/autodeck.py（組み立て）、eval/reach_bound.py（4T打ち切り）、eval/scorecard.measure_deck。"""
import argparse, json, sys
from multiprocessing import Pool
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dmsim.base import registry
from dmsim.base.workspace import load_rules
from dmsim.discovery import autodeck as AD
from dmsim.eval import loop_entry as L
from dmsim.eval import reach_bound as RB
from dmsim.eval.scorecard import measure_deck


def _one(a):
    entry, deck, sd, width = a
    return RB.reach_bound(load_rules(), entry, [sd], width=width, max_own_turn=RB.DECISION_OWN_TURN, deck=deck)[0]


def screen(entry, deck, n, width, workers):
    with Pool(workers) as p:
        rows = p.map(_one, [(entry, deck, sd, width) for sd in range(1, n + 1)], chunksize=1)
    s = RB.summarize(rows)
    s["mean_best"] = sum(r["best"] for r in rows) / len(rows)
    return s


def registry_entries():
    seen = []
    for r in registry.entries():
        n = registry.entry_name(r)
        if n and n not in seen and not n.endswith("_v1"):
            seen.append(n)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entries", nargs="*"); ap.add_argument("--screen-n", type=int, default=20); ap.add_argument("--screen-width", type=int, default=40)
    ap.add_argument("--top", type=int, default=2); ap.add_argument("--confirm-games", type=int, default=24); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    rules = load_rules()
    from dmsim.discovery import basebuild as B
    raw = B._raw_cards(rules)
    results = []
    for entry in a.entries or registry_entries():
        try:
            ls = L.load(entry)
            decks = AD.design_decks(rules, ls, raw=raw)
        except Exception as ex:
            print("skip", entry, repr(ex)[:100], flush=True); continue
        scored = []
        for name, deck in decks.items():
            s = screen(entry, deck, a.screen_n, a.screen_width, a.workers)
            scored.append({"entry": entry, "mix": name, "deck": deck, "within4": s["within4"], "reached": s["reached"], "mean_best": s["mean_best"]})
            print("screen", entry, name, round(s["within4"], 3), round(s["mean_best"], 3), flush=True)
        scored.sort(key=AD.rank_key, reverse=True)
        for r in scored[:a.top]:
            m = measure_deck(rules, entry, r["deck"], range(1, a.confirm_games + 1), max_turn=4)
            r["kill_3_4"], r["entry_reach"] = m["kill_3_4"], m["entry_reach"]
            print("confirm", entry, r["mix"], r["kill_3_4"], r["entry_reach"], flush=True)
        results += scored
    results.sort(key=AD.rank_key, reverse=True)
    if not a.no_write:
        out = ROOT / "data/decks/auto"; out.mkdir(parents=True, exist_ok=True)
        for r in results:
            if "kill_3_4" in r:
                tag = r["entry"].replace("/", "_")
                (out / f"autodeck_{tag}_{r['mix']}.yaml").write_text(yaml.safe_dump(
                    {"name": f"autodeck_{tag}_{r['mix']}", "note": "tools/auto_deck.py が登録簿の入口から自動で組んだ案", "entry": r["entry"], "deck": r["deck"]},
                    allow_unicode=True, sort_keys=False), encoding="utf-8")
        (ROOT / "logs").mkdir(exist_ok=True)
        (ROOT / "logs/auto_deck.json").write_text(json.dumps([{k: v for k, v in r.items() if k != "deck"} for r in results], ensure_ascii=False, indent=1))
    for i, r in enumerate(results[:10], 1):
        print(i, r["entry"], r["mix"], {k: r.get(k) for k in ("kill_3_4", "entry_reach", "within4", "mean_best")})
if __name__ == "__main__":
    main()
