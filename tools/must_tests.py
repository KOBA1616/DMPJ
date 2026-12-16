"""マージ前の必須テストを1コマンドで回す（2026-12-16 見直し。CLAUDE.md の「マージ前の必須テスト」の実体）。

  python tools/must_tests.py              # 通常の PR（Rust 一致は各テストの先頭2 seed だけ）
  python tools/must_tests.py --full-rust  # Rust 一致を全数（rust/ を変えた PR では自動でこちらになる）

中身:
  1. Python 側: ルール・エンジン・登録簿・層の向き・カードID・実カード・成績表（約110秒）
  2. Rust 側: dmcore との接続・一致（dmcore が無い環境では skip。ある環境では絞って数分）
  3. python tools/rust_sync.py --check が ok（Python エンジンの変更に Rust の確認が追いついているか）

Rust 一致の全数（test_rust_*.py、約40分）は、エンジンを変えた時に rust_sync が回してからスタンプを記録する。
スタンプは Python 側のエンジンのファイルだけを見ていて rust/ の変更を見ないので、rust/ を変えた PR は全数にする。

終了コード: 0=全部通った / 1=どれかが落ちた。最後に「Rust: 有り/無し・絞り/全数」を必ず出す
（報告の件数がばらつかないよう、件数はこの表示のまま書く）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PY_TESTS = [
    "tests/test_layers.py", "tests/test_registry.py", "tests/test_engine.py", "tests/test_engine_api.py",
    "tests/test_card_types.py", "tests/test_cardid.py", "tests/test_real_cards.py", "tests/test_scorecard.py",
    "tests/test_rust_schema_sync.py",
]
RUST_TESTS = ["tests/test_rust_connect.py", "tests/test_rust_engine.py", "tests/test_rustcore.py"]
QUICK_SEEDS = 2


def touches_rust() -> bool:
    """main からの差分（コミット済み＋作業中）が rust/ に触れているか。git が使えなければ False。"""
    names: set[str] = set()
    for cmd in (["git", "diff", "--name-only", "origin/main...HEAD"], ["git", "diff", "--name-only", "HEAD"]):
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            names.update(l.strip() for l in r.stdout.splitlines() if l.strip())
    return any(n.startswith("rust/") for n in names)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    full = "--full-rust" in argv or touches_rust()
    sys.path.insert(0, str(ROOT))
    from dmsim.engine import rustcore
    has_rust = rustcore.available()

    cmd = [sys.executable, "tools/run_quiet.py", "--", sys.executable, "-m", "pytest", *PY_TESTS, *RUST_TESTS]
    if not full:
        cmd.append(f"--rust-seeds={QUICK_SEEDS}")
    print("$", " ".join(cmd[cmd.index("--") + 1:]), flush=True)
    t = subprocess.run(cmd, cwd=ROOT)
    s = subprocess.run([sys.executable, "tools/rust_sync.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    stamp = (s.stdout.strip().splitlines() or ["?"])[-1]

    rust_mode = "全数" if full else f"各テスト先頭{QUICK_SEEDS} seed"
    print(f"\n必須テスト: pytest {'ok' if t.returncode == 0 else 'NG'} / rust_sync --check {stamp} / "
          f"Rust {'有り（' + rust_mode + '）' if has_rust else '無し（Rust 系は skip）'}")
    if s.returncode != 0:
        print("スタンプが古い: python tools/rust_sync.py を回し、verified_engine.txt も同じ PR に入れる")
    return 0 if t.returncode == 0 and s.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
