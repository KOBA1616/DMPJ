"""保存データの上限・ローテーション（S0、2026-12-05）。追記型ファイルと自動生成ファイルが無制限に増えないようにする汎用部品。
- rotate_jsonl: 行数が max_lines を超えたら、古い行を <name>.1.gz に追い出し（既存の .gz は上書き。世代は1つ）、新しい keep 行だけ残す。
- prune_files: ディレクトリの glob に合う自動生成ファイルを、新しい順に keep 件だけ残して消す（protect は消さない）。
- dir_report: 容量の計測（バイト・件数）。"""
from __future__ import annotations

import gzip
import os
from pathlib import Path


def rotate_jsonl(path, max_lines: int = 2000, keep: int | None = None) -> int:
    """max_lines 超なら古い行を gz に退避して keep 行（既定 max_lines の半分）に縮める。退避した行数を返す（超えていなければ 0）。"""
    p = Path(path)
    if not p.exists():
        return 0
    lines = p.read_text(encoding="utf-8").splitlines()
    if len(lines) <= max_lines:
        return 0
    keep = max_lines // 2 if keep is None else keep
    old, new = lines[:-keep] if keep else lines, lines[-keep:] if keep else []
    gz = p.with_name(p.name + ".1.gz")
    prev = gzip.decompress(gz.read_bytes()).decode("utf-8").splitlines() if gz.exists() else []
    merged = (prev + old)[-max_lines * 4:]   # 退避側も上限あり（古いものから捨てる）
    gz.write_bytes(gzip.compress(("\n".join(merged) + "\n").encode("utf-8")))
    p.write_text("".join(x + "\n" for x in new), encoding="utf-8")
    return len(old)


def prune_files(directory, pattern: str, keep: int, protect=()) -> list[str]:
    """pattern に合うファイルを更新が新しい順に keep 件残し、残りを消す。protect（名前）は数えず消さない。消した名前を返す。"""
    d = Path(directory)
    prot = set(protect)
    files = sorted((f for f in d.glob(pattern) if f.is_file() and f.name not in prot), key=lambda f: (f.stat().st_mtime, f.name), reverse=True)
    gone = []
    for f in files[keep:]:
        try:
            f.unlink()
            gone.append(f.name)
        except OSError:
            pass
    return gone


def dir_report(path) -> dict:
    p = Path(path)
    if p.is_file():
        return {"bytes": p.stat().st_size, "files": 1}
    b = n = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try:
                b += os.path.getsize(os.path.join(r, f))
                n += 1
            except OSError:
                pass
    return {"bytes": b, "files": n}
