"""発見の自動実行（1コマンド）。Claude の定期実行でも、Claude なし（cron 等）でも同じ。

  python tools/auto_hunt.py                       # configs/auto_hunt.yaml の設定で回す
  python tools/auto_hunt.py --seconds 600 --games 2
終了コード: 0=正常（登録・証明書があれば hunt_latest.json に出る）、1=1局以上でエラー。
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.discovery import autohunt as AH  # noqa: E402


RUST_SYNC_NAMES = {0: "ok", 2: "build_failed", 3: "tests_failed"}


def rust_sync() -> dict:
    """先頭で Rust の追従を確かめる（スタンプが古い時だけ作り直し・テスト・記録）。失敗しても止めず、Python だけで続ける。"""
    try:
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "rust_sync.py")], cwd=ROOT, timeout=600)   # 打ち切られる日次(30分上限)で使い切らない
        return {"code": r.returncode, "status": RUST_SYNC_NAMES.get(r.returncode, "error")}
    except Exception as e:   # maturin/cargo が無い環境など
        return {"code": -1, "status": f"error: {type(e).__name__}"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs" / "auto_hunt.yaml"))
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--games", type=int, help="1デッキあたりの対局数")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--no-rust-sync", action="store_true", help="先頭の Rust 追従確認を省く")
    a = ap.parse_args(argv)
    t_start = time.time()
    rs = rust_sync() if "--no-rust-sync" not in (argv if argv is not None else sys.argv[1:]) else {"status": "skipped"}
    cfg = AH.load_config(a.config, seconds=a.seconds, games_per_deck=a.games, seed=a.seed)
    cfg["total_seconds"] = max(cfg.get("total_seconds", 1500) - (time.time() - t_start), 60)   # Rust 追従に使った分を全体の上限から引く
    s = AH.run_hunt(load_rules(), cfg)
    latest = Path(AH.OUT) / "hunt_latest.json"
    try:   # Rust 追従の結果を hunt_latest.json に残す
        if latest.exists():
            d = json.loads(latest.read_text(encoding="utf-8"))
            d["rust_sync"] = rs
            latest.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass
    try:   # 登録簿の入口の点検と4T到達（新しく登録された入口にも当たる。残り予算の範囲）
        sys.path.insert(0, str(ROOT / "tools"))
        import audit_entries
        left = cfg.get("total_seconds", 1500) - (time.time() - t_start)
        au = audit_entries.run_daily(seconds=max(min(left, 300), 0))
        d = json.loads(latest.read_text(encoding="utf-8")); d["entry_audit"] = au
        # 登録簿に載った入口・経路のファイルがコミットから漏れないよう、未追跡のファイルを一覧に残す（日次のコミットはこの一覧も add する）
        st = subprocess.run(["git", "status", "--porcelain", "data/loops", "data/registry", "data/decks/auto", "data/discovery"], cwd=ROOT, capture_output=True, text=True).stdout
        d["files_to_commit"] = [l[3:] for l in st.splitlines() if l.strip()]
        # 今回登録・証明書になった id の入口・経路ファイルが実在するか（欠落は日次のコミットに入れ忘れた印。lw-05232228fad2 の再発防止）
        new_ids = set(s.get("registered") or []) | set(s.get("certified") or [])
        d["new_missing_files"] = [m for m in audit_entries.audit()["missing"] if m[0] in new_ids]
        if d["new_missing_files"]:
            print("WARNING 新規登録の入口/経路ファイルが無い:", d["new_missing_files"])
        latest.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("entry_audit:", len(au["audit_problems"]), "problems,", len(au["reach"]), "reach measured")
    except Exception as ex:   # noqa: BLE001  点検の失敗で日次を止めない
        print("entry_audit failed:", type(ex).__name__, ex)
    print("rust_sync:", rs["status"])
    print(json.dumps({k: s[k] for k in ("games", "errors", "stages", "registered", "certified", "regression_failed", "seconds")}, ensure_ascii=False))
    if s.get("killrate"):
        k = s["killrate"]
        print(json.dumps({"killrate": {x: k[x] for x in ("measured", "errors", "best", "meets_target", "target")}}, ensure_ascii=False))
    return 1 if s["errors"] or s["regression_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
