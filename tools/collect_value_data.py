"""汎用 V の学習データ集め: デッキ×相手で公平探索（大局観つき）を回し、各ターン終わりの特徴と結果ラベルを JSONL に残す。
  python tools/collect_value_data.py --decks saga,akashic --opps knight_dmc --seeds 100-120 --out logs/value_data/a.jsonl
学習: python tools/collect_value_data.py --fit logs/value_data/*.jsonl --exclude lock_tune,jashin_abyss  (未登録デッキを抜いて学び、測る)"""
import argparse, glob, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from dmsim import load_rules, play_api as PA  # noqa: E402
from dmsim.engine.core import Engine  # noqa: E402
from dmsim.autofix import generic_value as L  # noqa: E402
from eval_macro import deck  # noqa: E402


def collect(rules, d, o, seed, max_turn=8, budget=100, n_det=2):
    eng = Engine.new_game(rules, [deck(d), deck(o)], seed, 0)
    vf = PA.macro_value_fn(deck(d))
    snaps = []
    pc = PA.PlayConfig(seed=seed, max_turn=max_turn, budget=budget, n_det=n_det, value_fn=vf)
    end = PA.play_turns(eng, pc, PA.InfoLevel.FAIR, on_turn=lambda e, ot, n: snaps.append((ot, L.features(e, 0, vf.routes))) and False)
    r = end.s.result or {}
    won = (r["turn"] + 1) // 2 if r.get("winner") == 0 else None
    y = L.label(won, max_turn)
    return [{"deck": d, "opp": o, "seed": seed, "t": t, "x": x, "y": y} for t, x in snaps]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--decks"); ap.add_argument("--opps", default="knight_dmc"); ap.add_argument("--seeds", default="100-110")
    ap.add_argument("--out"); ap.add_argument("--fit", nargs="*"); ap.add_argument("--exclude", default="")
    a = ap.parse_args(argv)
    if a.fit is not None:
        ex = set(a.exclude.split(",")) - {""}
        rows = [json.loads(l) for f in a.fit for g in glob.glob(f) for l in open(g, encoding="utf-8")]
        rows = [r for r in rows if r["deck"] not in ex]
        m = L.fit([r["x"] + [r["y"]] for r in rows])
        print(json.dumps({"rows": len(rows), "decks": sorted({r["deck"] for r in rows}), "model": bool(m)}, ensure_ascii=False))
        if m:
            L.save(m)
        return
    lo, hi = map(int, a.seeds.split("-")); rules = load_rules()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "a", encoding="utf-8") as f:
        for d in a.decks.split(","):
            for o in a.opps.split(","):
                for s in range(lo, hi):
                    for r in collect(rules, d, o, s):
                        f.write(json.dumps(r) + "\n")
                    f.flush()


if __name__ == "__main__":
    main()
