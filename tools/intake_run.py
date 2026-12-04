"""発見側の出力（JSON/YAML）を run_candidate へまとめて流し、段1・段2の数を出す（手で1回流す用）。
使い方: python tools/intake_run.py <ファイル> [--key rows|bases|synergy_hunt] [--limit N] [--layouts cycle,double] [--tmp]
--tmp: 登録簿は一時フォルダへ書く（リポジトリを汚さない。既定）。--real で本物の登録簿へ（verify.register 経由）。"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.discovery import intake as I  # noqa: E402


def load_rows(path, key=None):
    p = Path(path)
    d = yaml.safe_load(p.read_text(encoding="utf-8")) if p.suffix in (".yaml", ".yml") else json.loads(p.read_text(encoding="utf-8"))
    if isinstance(d, dict):
        d = d[key] if key else next(v for v in d.values() if isinstance(v, list))
    return d


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--key")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--layouts", default="cycle")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--wins", type=int, default=0, help="蓄積から引く勝ち手段の数（0=引かない）")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    a.file = str(Path(a.file).resolve())
    if a.out:
        a.out = str(Path(a.out).resolve())
    rows = load_rows(a.file, a.key)
    if a.limit:
        rows = rows[: a.limit]
    rules = load_rules(only_approved=False)
    kw = {}
    if not a.real:
        tmp = Path(tempfile.mkdtemp(prefix="intake_"))
        kw = {"path": tmp / "registry.yaml"}   # 入口局面・デッキは verify が REPO 基準で読むので root は既定（リポジトリ）のまま
    res = I.run_rows(rules, rows, layouts=tuple(a.layouts.split(",")), workers=a.workers, wins=a.wins, log=lambda r: print(json.dumps(r, ensure_ascii=False)), **kw)
    print(f"n={res['n']} 段1(ループ)={res['loops']} 段2(検証通過)={res['passed']}（うち勝ち手段を足した組 {res['wins_passed']}） errors={res['errors']}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
