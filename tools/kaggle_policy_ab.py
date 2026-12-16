#!/usr/bin/env python3
"""案C の A/B（tools/policy_order_ab.py）を Kaggle 上で回す。学習カーネルの出力 npz を kernel_sources で読む。

このクラウド環境からは www.kaggleusercontent.com（出力のダウンロード先）に届かないため、npz を落とさずに Kaggle 側で測る。
コードは学習と同じ非公開データセット kb1616/dmpj-code（tools/kaggle_train_chain.py upload-code で最新に）。

  python tools/kaggle_policy_ab.py push --model-kernel dmpj-p27t-s1-b1 --model-path run/final_model.npz --tag s1b1
  python tools/kaggle_policy_ab.py status --tag s1b1
  python tools/kaggle_policy_ab.py pull --tag s1b1 -o out/   # 要約 json（小さい）
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from kaggle_train_chain import CODE_DATASET, OWNER, run_cli  # noqa: E402

RUNNER = r'''
import glob, json, os, shutil, subprocess, sys, tarfile, time
P = json.loads(%(params)r)
CODE = "/kaggle/temp_code"
os.makedirs(CODE, exist_ok=True)
tars = [t for t in glob.glob("/kaggle/input/**/dmpj-code.tar.gz", recursive=True) if os.path.isfile(t)]
if tars:
    with tarfile.open(tars[0]) as tf:
        tf.extractall(CODE)
else:
    init = glob.glob("/kaggle/input/**/dmsim/__init__.py", recursive=True)[0]
    shutil.copytree(os.path.dirname(os.path.dirname(init)), CODE, dirs_exist_ok=True)
cand = [p for p in glob.glob("/kaggle/input/**/" + P["model_path"], recursive=True)]
if not cand:
    sys.exit("モデルが見つからない: " + P["model_path"])
cmd = [sys.executable, "tools/policy_order_ab.py", "--model", cand[0], "--games", str(P["games"]),
       "--info", P["info"], "--width", str(P["width"]), "--budget", str(P["budget"]),
       "--beam-prior", str(P["beam_prior"]), "--workers", str(P["workers"]), "--tag", P["tag"]]
env = dict(os.environ, DMSIM_RUST="0", PYTHONUNBUFFERED="1")
t0 = time.time()
with open("/kaggle/working/ab.log", "w") as f:
    f.write(json.dumps(P, ensure_ascii=False) + "\n")
    proc = subprocess.Popen(cmd, cwd=CODE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        sys.stdout.write(line); f.write(line); f.flush()
    rc = proc.wait()
    f.write("exit %%d, %%.0fs\n" %% (rc, time.time() - t0))
for p in glob.glob(CODE + "/data/results/policy_ab*"):   # 局ごとの jsonl と要約を出力へ
    shutil.copy(p, "/kaggle/working/")
sys.exit(rc)
'''


def slug(tag: str) -> str:
    return f"dmpj-policy-ab-{tag}"


def cmd_push(a) -> int:
    params = {"model_path": a.model_path, "games": a.games, "info": a.info, "width": a.width, "budget": a.budget,
              "beam_prior": a.beam_prior, "workers": a.workers, "tag": a.tag}
    with tempfile.TemporaryDirectory() as td:
        meta = {"id": f"{OWNER}/{slug(a.tag)}", "title": slug(a.tag), "code_file": "run.py", "language": "python",
                "kernel_type": "script", "is_private": True, "enable_gpu": False, "enable_tpu": False,
                "enable_internet": False, "dataset_sources": [CODE_DATASET],
                "kernel_sources": [f"{OWNER}/{a.model_kernel}"]}
        Path(td, "kernel-metadata.json").write_text(json.dumps(meta))
        Path(td, "run.py").write_text(RUNNER % {"params": json.dumps(params)})
        print(run_cli("kernels", "push", "-p", td))
    return 0


def cmd_status(a) -> int:
    print(run_cli("kernels", "status", f"{OWNER}/{slug(a.tag)}"))
    return 0


def cmd_pull(a) -> int:
    print(run_cli("kernels", "output", f"{OWNER}/{slug(a.tag)}", "-p", a.o, "--file-pattern", r"policy_ab_summary.*|ab\.log"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("push")
    p.add_argument("--model-kernel", required=True, help="学習カーネルのスラッグ（例 dmpj-p27t-s1-b1）")
    p.add_argument("--model-path", default="run/final_model.npz")
    p.add_argument("--tag", required=True)
    p.add_argument("--games", type=int, default=48)
    p.add_argument("--info", default="cheat,fair")
    p.add_argument("--width", type=int, default=300)
    p.add_argument("--budget", type=int, default=6000)
    p.add_argument("--beam-prior", type=float, default=0.0)
    p.add_argument("--workers", type=int, default=4)
    for n in ("status", "pull"):
        q = sub.add_parser(n)
        q.add_argument("--tag", required=True)
        if n == "pull":
            q.add_argument("-o", default="out")
    a = ap.parse_args()
    return {"push": cmd_push, "status": cmd_status, "pull": cmd_pull}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
