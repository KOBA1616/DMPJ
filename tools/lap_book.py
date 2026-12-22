"""周のまとめ手の本（周の列と勝利盤面 M'）を入口から自動で作る（eval.lapbook.derive。試作、2026-12-22）。

  python tools/lap_book.py auto/saga_user_v1_m --refs 1-5 --out data/loops/lapbook/saga_user_v1_m.json
基準シードごとに並列で求め、合わせてから、満たしても勝てないことの多い M' を落とす。作れない時は理由を JSON の reason に残す。
使う時: python tools/measure_kill_through.py DECK ENTRY --info fair --laps <この JSON>"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("entry")
    ap.add_argument("--refs", default="1-5", help="基準シードの範囲。測定に使うシードと重ねない")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tests"))
    from _conv_cache import full_rules
    from dmsim.base.parallel import map_ordered
    from dmsim.discovery.killrate import auto_entries
    from dmsim.eval import lapbook as B
    rules, certs = full_rules(), auto_entries()
    lo, _, hi = a.refs.partition("-")

    def one(sd):
        b = B.derive(rules, a.entry, [sd], runs=a.runs, certs=certs)
        return b.dump(), [B.asdict(g) for g in b.raw[0]], b.raw[1]
    book = B.combine(a.entry, map_ordered(one, list(range(int(lo), int(hi or lo) + 1)), a.workers))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps([book.dump()], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"entry": a.entry, "moves": len(book.moves), "goals": len(book.goals), "reason": book.reason, "info": book.info}, ensure_ascii=False))
    for g in book.goals:
        print("  M'", {k: v for k, v in B.asdict(g).items() if v})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
