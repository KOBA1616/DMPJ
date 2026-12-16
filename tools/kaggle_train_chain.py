#!/usr/bin/env python3
"""Kaggle で学習をブロックに分けて続きから回す（12時間上限への対応）。

1ブロック = 1つの Kaggle カーネル（CPU、インターネットなし）。
ブロック k は、ブロック k-1 のカーネル出力（作業ディレクトリ run/）を入力に
取り、tools/phase27p_prod_train.py --resume で --total-games まで進める。
コードは非公開データセット（既定 kb1616/dmpj-code、git archive の tar.gz）
から展開する。

  python tools/kaggle_train_chain.py upload-code            # コードを上げ直す（新しい版）
  python tools/kaggle_train_chain.py push --shard 1 --block 1
  python tools/kaggle_train_chain.py status --shard 1 --blocks 4
  python tools/kaggle_train_chain.py log --shard 1 --block 1    # ガード曲線と結果
  python tools/kaggle_train_chain.py pull --shard 1 --block 4 -o out/

シャードの設定（種・相手の混合比）は SHARDS に置く。ブロックの局数は
--games-per-block（既定 5000）。Kaggle の API は tools/kaggle_cli.py 経由。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "tools/kaggle_cli.py")]
OWNER = "kb1616"
# 学習中のカーネルと別の版のコードで回したい時（A/B 等）は KAGGLE_CODE_DATASET で別名にする
CODE_DATASET = os.environ.get("KAGGLE_CODE_DATASET", f"{OWNER}/dmpj-code")

PHASE27_MIX = "mirror=0.45,snapshot=0.20,greedy=0.15,search=0.10,charge=0.10"
# 2シャードは混合比だけ変えて比べる（トリガーデッキ相手を混ぜる効果の A/B）。
SHARDS = {
    1: {"seed": 27, "mix": "mirror=0.35,snapshot=0.20,greedy=0.10,"
                           "search=0.10,charge=0.05,trigger=0.20"},
    2: {"seed": 28, "mix": PHASE27_MIX},
}
COMMON = {"deck": "targets", "guard_metric": "kill4", "guard_games": 40,
          "guard_every_games": 200, "games_per_iter": 20}

RUNNER = r'''
import glob, json, os, shutil, subprocess, sys, tarfile, time
P = json.loads(%(params)r)
CODE = "/kaggle/temp_code"
WORK = "/kaggle/working/run"
os.makedirs(CODE, exist_ok=True)
tars = glob.glob("/kaggle/input/**/dmpj-code.tar.gz", recursive=True)
tars = [t for t in tars if os.path.isfile(t)]
if tars:
    with tarfile.open(tars[0]) as tf:
        tf.extractall(CODE)
else:  # データセット側で展開済みの場合
    init = glob.glob("/kaggle/input/**/dmsim/__init__.py", recursive=True)[0]
    shutil.copytree(os.path.dirname(os.path.dirname(init)), CODE, dirs_exist_ok=True)
resume = []
if P["prev"]:
    prog = [p for p in glob.glob("/kaggle/input/**/run/progress.json", recursive=True)]
    if not prog:
        sys.exit("前のブロックの run/progress.json が見つからない")
    prev_root = os.path.dirname(os.path.dirname(prog[0]))
    shutil.copytree(prev_root, "/kaggle/working", dirs_exist_ok=True)
    resume = ["--resume"]
cmd = [sys.executable, "tools/phase27p_prod_train.py",
       "--deck", P["deck"], "--guard-metric", P["guard_metric"],
       "--guard-games", str(P["guard_games"]),
       "--guard-every-games", str(P["guard_every_games"]),
       "--games-per-iter", str(P["games_per_iter"]),
       "--total-games", str(P["total_games"]), "--imitate-3t", "off",
       "--mix", P["mix"], "--seed", str(P["seed"]),
       "--work-dir", WORK, "--out-name", "final_model.npz"] + resume
env = dict(os.environ, DMSIM_RUST="0", PYTHONUNBUFFERED="1")
log = "/kaggle/working/train_block%%d.log" %% P["block"]
t0 = time.time()
with open(log, "w") as f:
    f.write(json.dumps(P, ensure_ascii=False) + "\n")
    proc = subprocess.Popen(cmd, cwd=CODE, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        sys.stdout.write(line)
        f.write(line)
        f.flush()
    rc = proc.wait()
    f.write("exit %%d, %%.0fs\n" %% (rc, time.time() - t0))
# 次のブロックへ渡す分だけ残す: 最新と選択中のチェックポイント
keep = set()
cks = sorted(glob.glob(WORK + "/checkpoints/ckpt_*.npz"),
             key=lambda p: int(p.rsplit("_", 1)[1].split(".")[0]))
if cks:
    keep.add(cks[-1])
sel = WORK + "/selection.json"
if os.path.exists(sel):
    g = json.load(open(sel))["selection"]["selected_games"]
    keep.add(WORK + "/checkpoints/ckpt_%%d.npz" %% g)
for p in cks:
    if p not in keep:
        os.remove(p)
shutil.rmtree(WORK + "/snapshots", ignore_errors=True)
sys.exit(rc)
'''


def slug(shard: int, block: int) -> str:
    return f"dmpj-p27t-s{shard}-b{block}"


def run_cli(*args: str) -> str:
    r = subprocess.run(CLI + list(args), capture_output=True, text=True)
    out = r.stdout + r.stderr
    # 認証の案内文（接続方法の都合で毎回出る）は落とす
    keep = [ln for ln in out.splitlines()
            if ln.strip() and not any(w in ln for w in (
                "Authentication required", "Kaggle account", "account/login",
                "OAuth", "No token to manage", "kaggle auth login",
                "generate an API token", "settings/api", "supply it",
                "Option A", "Option B", "KAGGLE_API_TOKEN=", "access_token"))]
    return "\n".join(keep)


def cmd_upload_code(a) -> int:
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["git", "archive", "--format=tar.gz", "-o",
                        f"{td}/dmpj-code.tar.gz", "HEAD", "--", "dmsim",
                        "tools", "configs", "data", "pyproject.toml"],
                       cwd=ROOT, check=True)
        Path(td, "dataset-metadata.json").write_text(json.dumps(
            {"title": CODE_DATASET.split("/")[1], "id": CODE_DATASET,
             "licenses": [{"name": "unknown"}], "isPrivate": True}))
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                              cwd=ROOT, capture_output=True, text=True).stdout.strip()
        out = run_cli("datasets", "version", "-p", td, "-m", f"code {head}")
        if any(w in out for w in ("404", "403", "Not Found")):   # 初回は作成（未作成の版更新は 403 か 404）
            out = run_cli("datasets", "create", "-p", td)
        print(out)
    return 0


def cmd_push(a) -> int:
    sh = SHARDS[a.shard]
    params = dict(COMMON, seed=sh["seed"], mix=sh["mix"], shard=a.shard,
                  block=a.block,
                  total_games=a.total_games or a.block * a.games_per_block,
                  prev=slug(a.shard, a.block - 1) if a.block > 1 else None)
    s = slug(a.shard, a.block)
    meta = {"id": f"{OWNER}/{s}", "title": s, "code_file": "run.py",
            "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": False, "enable_tpu": False,
            "enable_internet": False, "dataset_sources": [CODE_DATASET],
            "kernel_sources": [f"{OWNER}/{params['prev']}"] if params["prev"] else [],
            "competition_sources": [], "model_sources": []}
    with tempfile.TemporaryDirectory() as td:
        Path(td, "run.py").write_text(RUNNER % {"params": json.dumps(params)})
        Path(td, "kernel-metadata.json").write_text(json.dumps(meta, indent=1))
        if a.dry_run:
            print(Path(td, "kernel-metadata.json").read_text())
            print(Path(td, "run.py").read_text())
            return 0
        print(run_cli("kernels", "push", "-p", td))
    return 0


def cmd_status(a) -> int:
    for b in range(1, a.blocks + 1):
        print(f"{slug(a.shard, b)}: {run_cli('kernels', 'status', f'{OWNER}/{slug(a.shard, b)}')}")
    return 0


def cmd_log(a) -> int:
    """実行後のログを API から読む（出力ファイルの取得先 www.kaggleusercontent.com が
    許可されていない環境でも読める）。"""
    import urllib.request
    req = urllib.request.Request(
        "https://www.kaggle.com/api/v1/kernels.KernelsApiService/ListKernelSessionOutput",
        data=json.dumps({"userName": OWNER, "kernelSlug": slug(a.shard, a.block)}).encode(),
        headers={"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req))
    try:
        txt = "".join(e.get("data", "") for e in json.loads(d.get("log") or "[]"))
    except ValueError:
        txt = d.get("log") or ""
    print("files:", [f["fileName"] for f in d.get("files", [])])
    lines = txt.splitlines()
    print("\n".join(lines if a.all else [ln for ln in lines if "guard" in ln
                     or "学習完了" in ln or "相手 " in ln or "最終" in ln
                     or "Error" in ln or "Traceback" in ln]))
    return 0


def cmd_pull(a) -> int:
    print(run_cli("kernels", "output", f"{OWNER}/{slug(a.shard, a.block)}",
                  "-p", a.out))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("upload-code")
    p = sub.add_parser("push")
    p.add_argument("--shard", type=int, required=True, choices=sorted(SHARDS))
    p.add_argument("--block", type=int, required=True)
    p.add_argument("--games-per-block", type=int, default=5000)
    p.add_argument("--total-games", type=int, default=None,
                   help="このブロックで到達する累計局数（既定は block×games-per-block）")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("status")
    p.add_argument("--shard", type=int, required=True)
    p.add_argument("--blocks", type=int, default=4)
    p = sub.add_parser("log")
    p.add_argument("--shard", type=int, required=True)
    p.add_argument("--block", type=int, required=True)
    p.add_argument("--all", action="store_true")
    p = sub.add_parser("pull")
    p.add_argument("--shard", type=int, required=True)
    p.add_argument("--block", type=int, required=True)
    p.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    return {"upload-code": cmd_upload_code, "push": cmd_push,
            "status": cmd_status, "log": cmd_log, "pull": cmd_pull}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
