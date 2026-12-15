"""Rust エンジン(dmcore)が名前を扱えていない op を一覧する（Python の OP_ARGS と rust/dmcore/src の文字列照合）。
扱えない op に当たると Rust は Unsupported を返し Python 版へ落ちる（結果はずれない）。どれを移植すれば高速化に効くかの目安。
  python tools/rust_coverage.py [--json]"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dmsim.base.opvocab import OP_ARGS  # noqa: E402


def uncovered() -> list[str]:
    src = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "rust/dmcore/src").glob("*.rs")))
    return sorted(o for o in OP_ARGS if f'"{o}"' not in src)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    miss = uncovered()
    if a.json:
        print(json.dumps({"ops": len(OP_ARGS), "uncovered": miss}, ensure_ascii=False))
    else:
        print(f"op {len(OP_ARGS)} 種のうち Rust 未対応 {len(miss)} 種: {', '.join(miss)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
