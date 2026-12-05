"""墓地への仕込み手段の自動提案（静的）の CLI。本体は dmsim.deckplan.prep_scan。
使い方: python tools/suggest_prep.py [--limit N] [--from hand,deck,mana]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dmsim.deckplan.prep_scan import SRC_ZONES, prep_sources, scan  # noqa: E402,F401  旧 import 互換（tests・他ツール）

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--from", dest="frm", default="")
    a = ap.parse_args(argv)
    want = set(filter(None, a.frm.split(",")))
    rows = [r for r in scan() if not want or want & set(r["from"])]
    rows.sort(key=lambda r: (r["cost"] if isinstance(r["cost"], int) else 99, r["name"]))
    for r in rows[: a.limit]:
        print(f'{r["name"]}\tcost={r["cost"]}\tfrom={",".join(r["from"])}\t{r["file"]}')
    print(f"# {len(rows)} 件", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
