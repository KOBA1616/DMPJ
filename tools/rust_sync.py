"""Rust エンジンの追従確認を自動で行う（エンジンを変えた後・日次ルーティン・クラウド/ローカル共通）。

  python tools/rust_sync.py            # スタンプが古ければ dmcore を作り直し、tests/test_rust_*.py を通したらスタンプを記録し直す
  python tools/rust_sync.py --check    # 作り直さず、スタンプが今のエンジンと一致するかだけ見る（0=一致 / 1=古い）
  python tools/rust_sync.py --force    # 一致していても作り直して確かめる

終了コード: 0=一致（または確認して記録した）/ 1=古い（--check）/ 2=ビルド失敗 / 3=テスト失敗（Rust 側の追従が必要。
失敗テストの名前を表示する。記録は更新しないので、探索・対局は Python だけで動き続ける）。
全文のログは logs/quiet/ に残る（tools/run_quiet.py 経由）。
"""
import glob
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from dmsim.engine import rustcore  # noqa: E402


def _run(cmd, **kw):
    print("$", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, **kw)


def stamp_ok() -> bool:
    try:
        return open(rustcore.STAMP, encoding="utf-8").read().split()[0] == rustcore.engine_hash()
    except (OSError, IndexError):
        return False


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ok = stamp_ok()
    if "--check" in argv:
        print("ok" if ok else "stale")
        return 0 if ok else 1
    if ok and "--force" not in argv:
        print("スタンプは今のエンジンと一致しているので何もしない（--force で作り直して確かめる）")
        return 0
    wheels = os.path.join(ROOT, "rust", "dmcore", "target", "rust_sync_wheels")
    for old in glob.glob(os.path.join(wheels, "*.whl")):
        os.remove(old)
    b = _run([sys.executable, "-m", "maturin", "build", "--release", "-m", "rust/dmcore/Cargo.toml", "-o", wheels])
    whl = glob.glob(os.path.join(wheels, "*.whl"))
    if b.returncode != 0 or not whl:
        print("ビルド失敗: pip install maturin と cargo を確認")
        return 2
    _run([sys.executable, "-m", "pip", "install", "--force-reinstall", "-q", whl[0]], check=True)
    tests = sorted(glob.glob(os.path.join(ROOT, "tests", "test_rust*.py")))
    t = _run([sys.executable, "tools/run_quiet.py", "--", "pytest", *tests, "-p", "no:cacheprovider"])
    if t.returncode != 0:
        print("テスト失敗: Python エンジンの変更に Rust が追いついていない。上の FAILED の差分（path）を見て "
              "rust/dmcore/src/engine.rs に同じ変更を入れる。記録は更新しない（Python だけで動く）")
        return 3
    _run([sys.executable, "tools/rust_stamp.py"], check=True)
    print("Rust の一致を確かめ、スタンプを記録した。rust/dmcore/verified_engine.txt をコミットする")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
