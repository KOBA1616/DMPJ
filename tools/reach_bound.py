"""到達の上限の測定（山札の真の順を見る試験モード）。dmsim/eval/reach_bound.py の窓口。
  python tools/run_quiet.py -- python tools/reach_bound.py --entries saga_v1 akashic_v1 --seeds 100 --width 100 --workers 4
結果は logs/reach_bound/<entry>.json に全文、画面には要約だけ。"""
import argparse, json, sys, time
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.base.workspace import load_rules
from dmsim.eval import reach_bound as RB

def _one(a):
    entry, sd, width, mt, deck, fill, mc = a
    return RB.reach_bound(load_rules(), entry, [sd], width=width, max_own_turn=mt, deck=deck, fill_any=fill, with_record=True, max_cands=mc)[0]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entries", nargs="+", required=True); ap.add_argument("--seeds", type=int, default=100)
    ap.add_argument("--width", type=int, default=100); ap.add_argument("--max-own-turn", type=int, default=RB.DECISION_OWN_TURN)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--deck", help="デッキyaml（入口のデッキの代わり）")
    ap.add_argument("--tag", default=""); ap.add_argument("--max-cands", type=int, default=6)
    ap.add_argument("--fill-any", action="store_true", help="穴埋めを札の種類によらない「墓地に合計7枚以上」で数える(穴埋め札が違うデッキ用)")
    a = ap.parse_args()
    deck = None
    if a.deck:
        from dmsim.cards.decks import load_deck
        deck = load_deck(a.deck)
    Path("logs/reach_bound").mkdir(parents=True, exist_ok=True)
    for entry in a.entries:
        t0 = time.time()
        with Pool(a.workers) as p:
            rows = p.map(_one, [(entry, sd, a.width, a.max_own_turn, deck, a.fill_any, a.max_cands) for sd in range(1, a.seeds + 1)], chunksize=1)
        s = RB.summarize(rows)
        RB.save_games(f"logs/reach_bound/games_{entry.replace('/', '_')}{a.tag}.jsonl", rows, entry=entry, deck_name=a.deck or "")
        for r in rows:
            r.pop("record", None)
        name = entry.replace("/", "_") + a.tag
        Path(f"logs/reach_bound/{name}.json").write_text(json.dumps({"width": a.width, "summary": s, "rows": rows}, ensure_ascii=False, indent=1))
        print(entry + a.tag, "w", a.width, json.dumps(s, ensure_ascii=False), f"{time.time()-t0:.0f}s", flush=True)
main()
