"""S0 記録(JSONL)の共通窓口: 1行1レコードの読み書きをここだけで行う。

- read_jsonl: 全行を list にする（空行は飛ばす。無いファイルは []）
- iter_jsonl: 1行ずつ返す（大きいファイル用）
- write_jsonl: 上書き（親フォルダは作る）
- append_jsonl: 追記（親フォルダは作る）
文字コードは utf-8、日本語はそのまま保存（ensure_ascii=False）。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Iterator


def iter_jsonl(path) -> Iterator[Any]:
    p = Path(path)
    if not p.exists():
        return
    with p.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def read_jsonl(path) -> list[Any]:
    return list(iter_jsonl(path))


def dumps_line(row: Any, **kw) -> str:
    return json.dumps(row, ensure_ascii=False, **kw)


def write_jsonl(path, rows: Iterable[Any], **kw) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(dumps_line(r, **kw) + "\n")


def append_jsonl(path, rows: Iterable[Any], **kw) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(dumps_line(r, **kw) + "\n")
