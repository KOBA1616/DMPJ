"""保存データの容量レポート。無制限に増えるものの現在サイズと上限を表にし、上限超過があれば終了コード1（日次診断から呼べる）。
使い方: python tools/storage_report.py [--rotate]   （--rotate で追記ログを今すぐ縮める）"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dmsim.base import retention  # noqa: E402

# (パス, 種類, 上限)  種類: bytes=合計バイト上限 / lines=jsonl 行数 / files=glob 件数
LIMITS = [
    ("data/loops/routebook.json", "bytes", 200_000),
    ("data/loops/route", "files", 80),
    ("data/registry", "bytes", 2_000_000),
    ("data/combohunt", "bytes", 1_000_000),
    ("data/discovery", "bytes", 3_000_000),
    ("data/cards", "bytes", 80_000_000),
    ("logs", "bytes", 500_000_000),
]


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    bad = 0
    if "--rotate" in argv:
        from dmsim.discovery import autohunt
        for nm in ("killrate_runs.jsonl", "hunt_runs.jsonl"):
            for p in ROOT.rglob(nm):
                n = retention.rotate_jsonl(p, max_lines=autohunt.ROTATE_LINES)
                print(f"rotate {p.relative_to(ROOT)}: {n} 行退避")
    for rel, kind, lim in LIMITS:
        p = ROOT / rel
        if not p.exists():
            continue
        rep = retention.dir_report(p)
        val = rep["files"] if kind == "files" else rep["bytes"]
        over = val > lim
        bad += over
        print(f"{'OVER' if over else 'ok  '} {rel}: {rep['bytes']:,}B {rep['files']}件 (上限 {lim:,}{'件' if kind == 'files' else 'B'})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
